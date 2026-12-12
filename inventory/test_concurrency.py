import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, time
from threading import Barrier

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.test import Client, TransactionTestCase
from django.urls import reverse

from inventory.models import Equipment, Reservation, ReservationStatus, Slot, Student


class ReservationConcurrencyTests(TransactionTestCase):
    def setUp(self):
        equipment = Equipment.objects.create(name="Projector")
        self.slot = Slot.objects.create(
            equipment=equipment, date=date(2027, 1, 15), start=time(9), end=time(10)
        )
        self.students = []
        self.clients = []
        for username in ("student-a", "student-b"):
            user = get_user_model().objects.create_user(username=username)
            student = Student.objects.create(user=user, name=username, class_name="1")
            client = Client(enforce_csrf_checks=True)
            client.force_login(user)
            page = client.get(reverse("availability"), {"date": self.slot.date})
            self.assertContains(page, 'name="csrfmiddlewaretoken"')
            self.students.append(student)
            self.clients.append(client)
        self.assertNotEqual(
            self.clients[0].cookies[settings.SESSION_COOKIE_NAME].value,
            self.clients[1].cookies[settings.SESSION_COOKIE_NAME].value,
        )

    def submit(self, client, **headers):
        return client.post(
            reverse("submit-reservation"),
            {
                "slot_id": self.slot.pk,
                "csrfmiddlewaretoken": client.cookies[settings.CSRF_COOKIE_NAME].value,
            },
            **headers,
        )

    def test_ac1_concurrent_submissions_have_one_winner_and_one_conflict(self):
        ready_to_lock = Barrier(2)

        def submit_concurrently(client):
            writer_connections = []

            def synchronize_write(execute, sql, params, many, context):
                if sql.startswith('UPDATE "inventory_equipment"'):
                    writer_connections.append(context["connection"].connection)
                    ready_to_lock.wait(timeout=10)
                return execute(sql, params, many, context)

            try:
                with connection.execute_wrapper(synchronize_write):
                    response = self.submit(client)
                return response, writer_connections[0]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit_concurrently, self.clients))
        (first, first_connection), (second, second_connection) = results
        self.assertIsNot(first_connection, second_connection)
        self.assertCountEqual([first.status_code, second.status_code], [302, 409])

        winner_index = 0 if first.status_code == 302 else 1
        winner, loser = (first, second) if winner_index == 0 else (second, first)
        self.assertRedirects(winner, reverse("my-reservations"), fetch_redirect_response=False)
        self.assertEqual(loser.json(), {"error": "时段已被占用，请刷新后重选"})
        self.assertEqual(Reservation.objects.count(), 1)
        reservation = Reservation.objects.get(slot=self.slot)
        self.assertEqual(reservation.status, ReservationStatus.PENDING)
        self.assertEqual(reservation.student, self.students[winner_index])

    def test_ac2_write_lock_timeout_can_be_retried_after_release(self):
        db_path = connection.settings_dict["NAME"]
        with closing(sqlite3.connect(db_path)) as lock_holder:
            lock_holder.execute("BEGIN IMMEDIATE")
            try:
                response = self.submit(self.clients[0])
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"error": "请重试"})
                browser_response = self.submit(self.clients[0], HTTP_ACCEPT="text/html")
                day_url = reverse("availability", query={"date": self.slot.date.isoformat()})
                self.assertContains(browser_response, "本次未创建预约", status_code=503)
                self.assertContains(
                    browser_response, f'<a href="{day_url}">返回当天重新查询</a>',
                    status_code=503, html=True,
                )
                self.assertNotContains(browser_response, "<form", status_code=503)
                self.assertFalse(Reservation.objects.exists())
            finally:
                lock_holder.rollback()

        day = self.clients[0].get(day_url)
        self.assertContains(day, f'name="slot_id" value="{self.slot.pk}"')
        response = self.submit(self.clients[0], HTTP_ACCEPT="text/html")
        self.assertRedirects(response, reverse("my-reservations"), fetch_redirect_response=False)
        self.assertEqual(Reservation.objects.count(), 1)
        reservation = Reservation.objects.get(slot=self.slot)
        self.assertEqual(reservation.status, ReservationStatus.PENDING)
        self.assertEqual(reservation.student, self.students[0])
