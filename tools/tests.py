from django.contrib.auth import get_user_model
from django.test import TestCase as DjangoTestCase
from django.urls import reverse

from .models import AITool, Draft


class TestCase(DjangoTestCase):
    """Logged-in client by default; the app requires login."""

    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user("me", password="pw12345!")
        self.client.force_login(self.user)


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
        super().setUp()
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


import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=_MEDIA)
class MediaTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_MEDIA, ignore_errors=True)

    def base(self, **extra):
        d = {"name": "M", "website": "m.com", "affiliate_application": "No"}
        d.update(extra)
        return d

    def test_upload_photos_on_create(self):
        files = [SimpleUploadedFile("a.png", b"\x89PNG" + b"0" * 50),
                 SimpleUploadedFile("b.jpg", b"0" * 50)]
        self.client.post(reverse("tool_create"), {**self.base(), "files": files})
        t = AITool.objects.get()
        self.assertEqual([m.kind for m in t.media.all()], ["image", "image"])
        m = t.media.get(original_name="a.png")
        self.assertEqual(m.original_name, "a.png")
        self.assertTrue(self.client.get(m.file.url if False else reverse("media", args=[m.file.name])).status_code == 200)

    def test_videos_are_not_uploadable(self):
        r = self.client.post(reverse("tool_create"), {
            **self.base(), "files": [SimpleUploadedFile("rec.mp4", b"0" * 100)]})
        self.assertContains(r, "Put videos on YouTube")
        self.assertEqual(AITool.objects.count(), 0)

    def test_rejects_bad_type_and_saves_nothing(self):
        r = self.client.post(reverse("tool_create"), {
            **self.base(), "files": [SimpleUploadedFile("x.exe", b"MZ")]})
        self.assertContains(r, "unsupported type")
        self.assertEqual(AITool.objects.count(), 0)

    def test_rejects_oversize_image(self):
        from . import uploads
        with self.settings():
            old = uploads.MAX_IMAGE_BYTES
            uploads.MAX_IMAGE_BYTES = 10
            try:
                r = self.client.post(reverse("tool_create"), {
                    **self.base(), "files": [SimpleUploadedFile("big.jpg", b"0" * 50)]})
            finally:
                uploads.MAX_IMAGE_BYTES = old
        self.assertContains(r, "too large")

    def test_edit_adds_and_deletes_media(self):
        t = AITool.objects.create(name="E", website="https://e.com")
        self.client.post(reverse("tool_edit", args=[t.pk]), {
            **self.base(name="E"), "files": [SimpleUploadedFile("p.jpg", b"0" * 20)]})
        m = t.media.get()
        import os
        path = m.file.path
        self.assertTrue(os.path.exists(path))
        self.assertContains(self.client.get(reverse("tool_edit", args=[t.pk])), "p.jpg")
        self.client.post(reverse("tool_edit", args=[t.pk]), {**self.base(name="E"), "delete_media": [m.pk]})
        self.assertEqual(t.media.count(), 0)
        self.assertFalse(os.path.exists(path))

    def test_range_requests(self):
        t = AITool.objects.create(name="R", website="https://r.com")
        from .models import ToolMedia
        m = ToolMedia.objects.create(tool=t, kind="video", original_name="v.mp4", size=100,
                                     file=SimpleUploadedFile("v.mp4", bytes(range(100))))
        url = reverse("media", args=[m.file.name])
        r = self.client.get(url, HTTP_RANGE="bytes=10-19")
        self.assertEqual(r.status_code, 206)
        self.assertEqual(b"".join(r.streaming_content), bytes(range(10, 20)))
        self.assertEqual(r["Content-Range"], "bytes 10-19/100")
        self.assertEqual(self.client.get(url, HTTP_RANGE="bytes=500-").status_code, 416)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_media_path_traversal_blocked(self):
        self.assertEqual(self.client.get("/media/../../etc/passwd").status_code, 404)
        self.assertEqual(self.client.get(reverse("media", args=["../manage.py"])).status_code, 404)


class LoginTests(DjangoTestCase):
    def test_pages_redirect_to_login_when_anonymous(self):
        for name, args in [("tool_create", []), ("tool_list", []), ("tool_edit", [1]),
                           ("draft_save", []), ("draft_clear", []), ("media", ["tools/1/x.png"])]:
            r = self.client.get(reverse(name, args=args))
            self.assertEqual(r.status_code, 302, name)
            self.assertTrue(r["Location"].startswith("/login/?next="), name)

    def test_anonymous_post_does_not_save(self):
        self.client.post(reverse("tool_create"), {"name": "X", "website": "x.com", "affiliate_application": "No"})
        self.assertEqual(AITool.objects.count(), 0)

    def test_login_flow_and_logout(self):
        get_user_model().objects.create_user("me", password="pw12345!")
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        bad = self.client.post(reverse("login"), {"username": "me", "password": "nope"})
        self.assertContains(bad, "Wrong username or password")
        ok = self.client.post(reverse("login"), {"username": "me", "password": "pw12345!"})
        self.assertRedirects(ok, reverse("tool_create"))
        self.assertEqual(self.client.get(reverse("tool_list")).status_code, 200)
        self.client.post(reverse("logout"))
        self.assertEqual(self.client.get(reverse("tool_list")).status_code, 302)

    def test_healthz_and_admin_login_stay_reachable(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        r = self.client.get("/admin/login/")
        self.assertEqual(r.status_code, 200)
