from django.test import TestCase
from django.urls import reverse

from .models import AITool, Draft


class ToolFormTests(TestCase):
    def post(self, **over):
        data = {"name": "Foo", "website": "foo.com", "affiliate_application": "No"}
        data.update(over)
        return self.client.post(reverse("tool_create"), data)

    def test_saves_row_and_adds_https(self):
        r = self.post()
        self.assertRedirects(r, "/")
        t = AITool.objects.get()
        self.assertEqual(t.website, "https://foo.com")
        self.assertEqual(t.affiliate_application, "No")

    def test_keeps_existing_scheme(self):
        self.post(website="http://foo.com")
        self.assertEqual(AITool.objects.get().website, "http://foo.com")

    def test_name_and_website_required(self):
        r = self.post(name="", website="")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(AITool.objects.count(), 0)

    def test_custom_price_tier(self):
        self.post(price_tier="Enterprise $99")
        self.assertEqual(AITool.objects.get().price_tier, "Enterprise $99")

    def test_each_submit_new_row(self):
        self.post(); self.post(name="Bar")
        self.assertEqual(AITool.objects.count(), 2)

    def test_pages_render(self):
        self.post()
        self.assertContains(self.client.get(reverse("tool_create")), "Add an AI tool")
        self.assertContains(self.client.get(reverse("tool_list")), "Foo")


class DraftTests(TestCase):
    def test_save_restore_and_clear_on_submit(self):
        import json
        r = self.client.post(reverse("draft_save"), json.dumps({"name": "Half", "bogus": "x"}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Draft.objects.get().data["name"], "Half")
        self.assertContains(self.client.get(reverse("tool_create")), 'value="Half"')
        self.client.post(reverse("tool_create"), {"name": "Half", "website": "a.com", "affiliate_application": "No"})
        self.assertEqual(Draft.objects.count(), 0)

    def test_clear(self):
        Draft.objects.create(pk=1, data={"name": "x"})
        self.client.post(reverse("draft_clear"))
        self.assertEqual(Draft.objects.count(), 0)


class PromptTests(TestCase):
    def test_copy_buttons_without_visible_prompt(self):
        r = self.client.get(reverse("tool_create"))
        self.assertContains(r, 'data-copy-prompt="features"')
        self.assertContains(r, 'data-copy-prompt="manual_vs_ai"')
        self.assertNotContains(r, "<textarea id=\"chatgpt-prompt\"")


class TestFieldsTests(TestCase):
    def test_new_fields_saved(self):
        self.client.post(reverse("tool_create"), {
            "name": "Foo", "website": "foo.com", "affiliate_application": "No",
            "tier_used": "Pro", "price_paid": "USD39", "task_tested": "Wrote a post",
            "media_link": "youtu.be/abc", "easy_to_use": "yes", "worth_the_price": "partly",
            "saves_time_or_money": "no", "verdict": "Good"})
        t = AITool.objects.get()
        self.assertEqual((t.tier_used, t.price_paid, t.verdict), ("Pro", "USD39", "Good"))
        self.assertEqual(t.media_link, "https://youtu.be/abc")
        self.assertEqual(t.get_worth_the_price_display(), "Breaks even")

    def test_new_fields_optional(self):
        self.client.post(reverse("tool_create"), {"name": "Foo", "website": "foo.com", "affiliate_application": "No"})
        self.assertEqual(AITool.objects.get().easy_to_use, "")


class HealthTests(TestCase):
    def test_healthz_ignores_allowed_hosts(self):
        r = self.client.get("/healthz", HTTP_HOST="127.0.0.1:8000")
        self.assertEqual((r.status_code, r.content), (200, b"ok"))
        with self.settings(ALLOWED_HOSTS=["example.com"]):
            r = self.client.get("/healthz", HTTP_HOST="127.0.0.1")
            self.assertEqual(r.status_code, 200)


class EditTests(TestCase):
    def setUp(self):
        self.tool = AITool.objects.create(name="Old", website="https://old.com", easy_to_use="yes")

    def test_edit_page_prefilled_without_draft_ui(self):
        r = self.client.get(reverse("tool_edit", args=[self.tool.pk]))
        self.assertContains(r, 'value="Old"')
        self.assertNotContains(r, "draft-status")
        self.assertNotContains(r, "draft.js")

    def test_edit_updates_same_row(self):
        r = self.client.post(reverse("tool_edit", args=[self.tool.pk]), {
            "name": "New", "website": "new.com", "affiliate_application": "Yes", "easy_to_use": "no"})
        self.assertRedirects(r, reverse("tool_list"))
        self.assertEqual(AITool.objects.count(), 1)
        t = AITool.objects.get()
        self.assertEqual((t.name, t.website, t.easy_to_use), ("New", "https://new.com", "no"))

    def test_edit_validates_and_404(self):
        r = self.client.post(reverse("tool_edit", args=[self.tool.pk]), {"name": "", "website": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(AITool.objects.get().name, "Old")
        self.assertEqual(self.client.get(reverse("tool_edit", args=[999])).status_code, 404)

    def test_list_links_to_edit(self):
        self.assertContains(self.client.get(reverse("tool_list")), reverse("tool_edit", args=[self.tool.pk]))

    def test_edit_does_not_touch_draft(self):
        Draft.objects.create(pk=1, data={"name": "keep"})
        self.client.post(reverse("tool_edit", args=[self.tool.pk]), {"name": "N", "website": "n.com", "affiliate_application": "No"})
        self.assertEqual(Draft.objects.count(), 1)
