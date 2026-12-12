"""Measure story 1.4 using the README demo dataset and a real browser."""

import argparse
from datetime import date
from time import perf_counter

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8015")
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--long-list-smoke", action="store_true")
    args = parser.parse_args()
    if (args.width is None) != (args.height is None):
        parser.error("--width and --height must be supplied together")
    viewport = {"width": args.width, "height": args.height} if args.width else None
    days = [15] * 5 if args.long_list_smoke else range(1, 21)
    required = 5 if args.long_list_smoke else 19
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=viewport) if viewport else browser.new_page()
        print(f"Viewport: {page.viewport_size}")
        print(f"Microsoft Edge {browser.version}")
        page.goto(f"{args.base_url}/login")
        page.locator('[name="username"]').fill("student-a")
        page.locator('[name="password"]').fill("LocalDemo-2027!")
        page.get_by_role("button", name="登录", exact=True).click()
        page.wait_for_url(f"{args.base_url}/availability")
        page.get_by_role("button", name="退出登录").wait_for()

        normal_count = 0
        within_limit = 0
        print("date,elapsed_ms,normal,expected_equipment,shown_equipment")
        for day in days:
            date_value = date(2027, 1, day).isoformat()
            if day <= 10:
                expected_names = [
                    f"Equipment {index + 1:03d}"
                    for index in range(100)
                    if ((day - 1) * 100 + index) % 3 == 2
                ]
            elif day == 15:
                expected_names = [f"Equipment {index:03d}" for index in range(1, 101)]
            else:
                expected_names = []
            page.locator("#id_date").fill(date_value)
            button = page.get_by_role("button", name="查询", exact=True)
            with page.expect_navigation(wait_until="domcontentloaded") as navigation:
                started = perf_counter()
                button.click()
            response = navigation.value
            # Wait for two frames so the resulting DOM has had a rendering opportunity.
            page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
            elapsed_ms = (perf_counter() - started) * 1000

            shown = page.locator("main section h2").all_text_contents()
            slot_count = page.locator("main section li").filter(has_text="09:00–10:00").count()
            empty_count = page.get_by_text("当天无可预约器材", exact=True).count()
            normal = (
                response is not None
                and response.status == 200
                and page.url == f"{args.base_url}/availability?date={date_value}"
                and shown == expected_names
                and slot_count == len(expected_names)
                and empty_count == int(not expected_names)
                and page.get_by_role("button", name="退出登录").count() == 1
            )
            normal_count += normal
            within_limit += normal and elapsed_ms <= 2000
            print(f"{date_value},{elapsed_ms:.2f},{normal},{len(expected_names)},{len(shown)}")
        print(
            f"normal={normal_count}/{len(days)}, "
            f"normal_within_2000ms={within_limit}/{len(days)}"
        )
        usability_ok = True
        if args.long_list_smoke:
            usability_ok = check_long_list(page)
        if args.long_list_smoke and (within_limit < required or not usability_ok):
            print("Expand to 20 queries using the same viewport without --long-list-smoke.")
        browser.close()
    return 0 if within_limit >= required and usability_ok else 1


def check_long_list(page):
    card = page.locator("main section").filter(
        has=page.get_by_role("heading", name="Equipment 099", exact=True)
    )
    button = card.get_by_role("button", name="预约", exact=True)
    notice = card.get_by_text(
        "提交后，该时段会立即被占用。待审核预约不能自行撤回或自动释放。管理员驳回后，器材启用且时段尚未开始时可重新预约。",
        exact=True,
    )
    no_overflow = page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    controls_found = button.count() == 1 and notice.count() == 1
    focus_visible = False
    if controls_found:
        button.scroll_into_view_if_needed()
        button.focus()
        page.keyboard.press("Shift+Tab")
        page.keyboard.press("Tab")
        focus_visible = button.evaluate(
            """element => {
                const style = getComputedStyle(element);
                return document.activeElement === element &&
                    element.matches(':focus-visible') &&
                    style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) > 0;
            }"""
        )
        controls_found = (
            button.is_visible() and notice.is_visible() and notice.evaluate(
                """element => {
                    const box = element.getBoundingClientRect();
                    return box.top >= 0 && box.bottom <= innerHeight;
                }"""
            )
        )
    print(
        f"Equipment 099 button and notice visible={controls_found}, "
        f"keyboard focus visible={focus_visible}, no horizontal overflow={no_overflow}"
    )
    return controls_found and focus_visible and no_overflow


if __name__ == "__main__":
    raise SystemExit(main())
