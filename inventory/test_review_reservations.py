from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from threading import Barrier

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection, connections
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils.timezone import localdate

from inventory.models import Equipment, Reservation, ReservationStatus, Slot, Student


class ReviewReservationTests(TransactionTestCase):
    def setUp(self):
        users = get_user_model().objects
        self.student_user = users.create_user("student")
        self.student = Student.objects.create(user=self.student_user, name="Student", class_name="A")
        self.slot = Slot.objects.create(
            equipment=Equipment.objects.create(name="Review camera"),
            date=localdate() + timedelta(days=1), start=time(9), end=time(10),
        )
        self.reservation = Reservation.objects.create(slot=self.slot, student=self.student)
        permission = Permission.objects.get(
            content_type__app_label="inventory", codename="review_reservation"
        )
        self.admins = [users.create_user(name, is_staff=True) for name in ("reviewer-a", "reviewer-b")]
        for user in self.admins:
            user.user_permissions.add(permission)
        self.queue = reverse("review-queue")
        self.action = reverse("review-reservation", args=[self.reservation.pk])

    def test_ac1_only_authorized_staff_can_read_or_submit(self):
        users = get_user_model().objects
        for user in (
            None, self.student_user, users.create_user("staff-without-permission", is_staff=True)
        ):
            with self.subTest(user=user):
                client = Client()
                if user is not None:
                    client.force_login(user)
                self.assertNotContains(client.get(self.queue), "Review camera", status_code=403)
                self.assertEqual(client.post(self.action, {"status": "approved"}).status_code, 403)
                self.reservation.refresh_from_db()
                self.assertEqual(self.reservation.status, ReservationStatus.PENDING)
                self.assertEqual(self.reservation.reviewer, "")
                self.assertIsNone(self.reservation.reviewed_by)

    def test_ac2_approved_still_occupies_and_shows_current_reviewer(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admins[0])
        self.assertContains(client.get(self.queue), "Review camera")
        self.assertEqual(client.get(self.action).status_code, 405)
        self.assertEqual(client.post(self.action, {"status": "approved"}).status_code, 403)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertEqual(client.post(self.action, {
            "status": "pending", "csrfmiddlewaretoken": token,
        }).status_code, 400)
        response = client.post(self.action, {
            "status": "approved", "reviewer": "forged", "reviewed_by": self.admins[1].pk,
            "csrfmiddlewaretoken": token,
        })
        self.assertRedirects(response, self.queue, fetch_redirect_response=False)
        self.assertNotContains(client.get(self.queue), "Review camera")
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.reviewed_by, self.admins[0])
        self.assertEqual(self.reservation.reviewer, "reviewer-a")

        client = Client()
        client.force_login(self.student_user)
        page = client.get(reverse("my-reservations"))
        self.assertContains(page, "通过")
        self.assertContains(page, "审核人：reviewer-a")
        self.assertNotContains(page, "forged")
        self.assertNotContains(
            client.get(reverse("availability"), {"date": self.slot.date}), "Review camera"
        )
        self.assertEqual(
            client.post(reverse("submit-reservation"), {"slot_id": self.slot.pk}).status_code, 409
        )

    def test_ac3_rejection_preserves_history_and_allows_new_reservation(self):
        self.client.force_login(self.admins[1])
        self.assertRedirects(
            self.client.post(self.action, {"status": "rejected"}),
            self.queue, fetch_redirect_response=False,
        )
        self.client.force_login(self.student_user)
        page = self.client.get(reverse("my-reservations"))
        self.assertContains(page, "驳回")
        self.assertContains(page, "审核人：reviewer-b")
        self.assertContains(
            self.client.get(reverse("availability"), {"date": self.slot.date}), "Review camera"
        )
        self.assertEqual(
            self.client.post(reverse("submit-reservation"), {"slot_id": self.slot.pk}).status_code, 302
        )
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, ReservationStatus.REJECTED)
        self.assertEqual(self.reservation.reviewed_by, self.admins[1])
        self.assertEqual(Reservation.objects.filter(slot=self.slot, status="pending").count(), 1)

    def test_ac4_concurrent_review_preserves_first_committed_result(self):
        ready = Barrier(2)
        clients = [Client() for _ in self.admins]
        for client, user in zip(clients, self.admins):
            client.force_login(user)
        outcomes = [ReservationStatus.APPROVED, ReservationStatus.REJECTED]

        def review(client, outcome):
            def synchronize(execute, sql, params, many, context):
                if sql.startswith('UPDATE "inventory_reservation"'):
                    ready.wait(timeout=10)
                return execute(sql, params, many, context)
            try:
                with connection.execute_wrapper(synchronize):
                    return client.post(self.action, {"status": outcome}).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(review, clients, outcomes))
        self.assertCountEqual(results, [302, 409])
        winner = results.index(302)
        loser = 1 - winner
        self.assertEqual(clients[loser].post(self.action, {"status": outcomes[loser]}).status_code, 409)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, outcomes[winner])
        self.assertEqual(self.reservation.reviewed_by, self.admins[winner])
        self.assertEqual(self.reservation.reviewer, self.admins[winner].get_username())
