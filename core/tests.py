import importlib
import os
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.db.utils import OperationalError

import config.settings as settings_module

from .models import ContactSubmission


class WebsiteTests(TestCase):
    def test_homepage_renders_with_static_asset_urls(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/static/logo.png")
        self.assertContains(response, "/static/12808277_1080_1920_30fps.mp4")
        self.assertContains(response, 'class="site-video" autoplay loop muted playsinline')
        self.assertContains(response, "Korva Global Corporation")
        self.assertContains(response, "[ Holding Entity · Nairobi, Kenya]")
        self.assertContains(response, "We develop digital platforms, community experiences and lifestyle spaces")
        self.assertContains(response, "Two subsidiaries. One shared direction.")
        self.assertContains(response, "Founder &amp; Chief Executive Officer")
        self.assertContains(response, "Co-Founder &amp; Chief Operating Officer")
        self.assertContains(response, "Open to partnerships and collaborations.")
        self.assertContains(response, "Tell us how you would like to work together.")

    def test_background_video_is_present_on_legal_pages(self):
        for page_name in ("privacy_policy", "terms_of_use"):
            with self.subTest(page=page_name):
                response = self.client.get(reverse(page_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "/static/12808277_1080_1920_30fps.mp4")
                self.assertContains(response, 'class="site-video" autoplay loop muted playsinline')

    @patch("core.views.send_mail", return_value=1)
    def test_valid_contact_submission_is_saved_emailed_and_redirected(self, mocked_send_mail):
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Test Visitor",
                "organization": "Example Group",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
                "website": "",
            },
        )
        self.assertRedirects(response, f"{reverse('home')}#contact")
        self.assertEqual(ContactSubmission.objects.count(), 1)
        mocked_send_mail.assert_called_once()
        self.assertEqual(mocked_send_mail.call_args.kwargs["recipient_list"], ["kkcorp524@gmail.com"])
        self.assertEqual(mocked_send_mail.call_args.kwargs["reply_to"], ["visitor@example.com"])

    @override_settings(IS_VERCEL=True)
    @patch("core.views.ContactSubmissionForm.save")
    @patch("core.views.get_supabase_client")
    def test_vercel_submission_uses_supabase_without_sqlite(self, mocked_get_supabase, mocked_save):
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Test Visitor",
                "organization": "Example Group",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
                "website": "",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Thank you. Your inquiry has been received.")
        mocked_get_supabase.return_value.table.assert_called_once_with("contact_submissions")
        mocked_save.assert_not_called()

    @patch("core.views.get_supabase_client")
    @patch("core.views.ContactSubmissionForm.save", side_effect=OperationalError("database unavailable"))
    def test_database_failure_falls_back_to_supabase(self, mocked_save, mocked_get_supabase):
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Test Visitor",
                "organization": "Example Group",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
                "website": "",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactSubmission.objects.count(), 0)
        self.assertContains(response, "Your inquiry was received and securely stored.")
        mocked_save.assert_called_once()
        mocked_get_supabase.return_value.table.assert_called_once_with("contact_submissions")
        mocked_get_supabase.return_value.table.return_value.insert.assert_called_once_with(
            {
                "full_name": "Test Visitor",
                "organization": "Example Group",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
            }
        )

    @patch("core.views.get_supabase_client")
    @patch("core.views.ContactSubmissionForm.save", side_effect=OperationalError("database unavailable"))
    @patch("core.views.send_mail", return_value=1)
    def test_supabase_failure_falls_back_to_email(self, mocked_send_mail, mocked_save, mocked_get_supabase):
        mocked_get_supabase.return_value.table.side_effect = RuntimeError("Supabase unavailable")
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Test Visitor",
                "organization": "Example Group",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
                "website": "",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your inquiry was emailed to our team.")
        mocked_save.assert_called_once()
        mocked_send_mail.assert_called_once()

    @patch("core.views.get_supabase_client")
    @patch("core.views.ContactSubmissionForm.save", side_effect=OperationalError("database unavailable"))
    @patch("core.views.send_mail", side_effect=OSError("email unavailable"))
    def test_all_storage_and_email_options_failing_returns_actionable_error(
        self, mocked_send_mail, mocked_save, mocked_get_supabase
    ):
        mocked_get_supabase.return_value.table.side_effect = RuntimeError("Supabase unavailable")
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Test Visitor",
                "organization": "Example Group",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
                "website": "",
            },
        )

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Please email hello@korvacorp.com directly.", status_code=503)
        mocked_save.assert_called_once()
        mocked_send_mail.assert_called_once()

    @patch("core.views.send_mail", return_value=0)
    def test_email_failure_keeps_submission_and_reports_fallback(self, mocked_send_mail):
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Test Visitor",
                "organization": "",
                "email": "visitor@example.com",
                "inquiry_type": "strategic_partnership",
                "message": "We would like to discuss a partnership.",
                "website": "",
            },
            follow=True,
        )
        self.assertEqual(ContactSubmission.objects.count(), 1)
        self.assertContains(response, "Your inquiry was saved, but we couldn&#x27;t email it right now.")
        mocked_send_mail.assert_called_once()

    def test_invalid_contact_submission_is_not_saved(self):
        response = self.client.post(reverse("home"), {"email": "not-an-email"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactSubmission.objects.count(), 0)
        self.assertContains(response, "Please enter a valid email address.")

    def test_honeypot_submission_is_not_saved(self):
        response = self.client.post(
            reverse("home"),
            {
                "full_name": "Bot",
                "organization": "",
                "email": "bot@example.com",
                "inquiry_type": "capital_alignment",
                "message": "Automated message.",
                "website": "https://spam.example",
            },
        )
        self.assertRedirects(response, f"{reverse('home')}#contact")
        self.assertEqual(ContactSubmission.objects.count(), 0)

    def test_missing_environment_defaults_to_local_development_settings(self):
        with patch.dict(os.environ, {}, clear=True), patch("dotenv.load_dotenv", return_value=False):
            reloaded = importlib.reload(settings_module)
            self.assertTrue(reloaded.DEBUG)
            self.assertTrue(reloaded.SECRET_KEY)
