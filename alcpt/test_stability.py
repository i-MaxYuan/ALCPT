from io import BytesIO
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError
from django.contrib import auth
from django.test import RequestFactory, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from PIL import Image

from Online_Exam.monitoring import location_only
from alcpt.email import email_verified, inspect_token, issue_token
from alcpt.managerfuncs.testmanager import calculate_score
from alcpt.models import Answer, AnswerSheet, Choice, Exam, Question, User
from alcpt.registration import logout
from alcpt.score_stats import recent_scores, standing
from alcpt.system import _stored_image


class StabilityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            reg_id="student",
            password="example",
            email="first@example.test",
            browser="old",
        )

    @patch("alcpt.registration.auth.logout")
    def test_late_logout_preserves_replacement_session_and_email(self, _):
        req = RequestFactory().get("/")
        req.user = self.user
        req.COOKIES["sessionid"] = "old"
        User.objects.filter(pk=self.user.pk).update(
            browser="new", email="second@example.test"
        )
        logout(req, relogin=True)
        self.user.refresh_from_db()
        self.assertEqual(self.user.browser, "new")
        self.assertEqual(self.user.email, "second@example.test")

    def test_same_score_same_rank(self):
        exam = Exam.objects.create(name="A")
        sheets = [
            AnswerSheet.objects.create(exam=exam, score=s, is_finished=True)
            for s in (80, 80, 100, 60)
        ]
        self.assertEqual(standing(sheets[0]), (4, 2, 50))
        self.assertEqual(standing(sheets[1]), (4, 2, 50))
        self.assertEqual(standing(sheets[3]), (4, 4, 12))

    def test_latest_eight_follow_submission(self):
        now = timezone.now()
        for i in range(9):
            sheet = AnswerSheet.objects.create(
                exam=Exam.objects.create(name=str(i)), score=i
            )
            AnswerSheet.objects.filter(pk=sheet.pk).update(
                finish_time=now - timezone.timedelta(days=i)
            )
        with self.assertNumQueries(1):
            rows = recent_scores(AnswerSheet.objects.all())
        self.assertEqual([s for _, s in rows], list(range(7, -1, -1)))

    def test_display_and_marking_match(self):
        question = Question.objects.create(q_type=1)
        Choice.objects.create(pk=22, question=question, c_content="wrong")
        Choice.objects.create(
            pk=13, question=question, c_content="right", is_answer=True
        )
        self.assertTrue(question.choice_set.all().ordered)
        self.assertEqual(
            list(question.choice_set.values_list("pk", flat=True)), [13, 22]
        )
        exam = Exam.objects.create(name="A")
        sheet = AnswerSheet.objects.create(exam=exam, user=self.user)
        Answer.objects.create(answer_sheet=sheet, question=question, selected=1)
        self.assertEqual(calculate_score(exam.pk, sheet), 100)
        self.assertEqual(sheet.history.first().score, 100)
        # The sheet has no participation flag, so it cannot contribute to the exam average.
        exam.refresh_from_db()
        self.assertEqual(exam.average_score, 0)

    def test_history_excludes_credentials(self):
        names = {f.name for f in User.history.model._meta.fields}
        self.assertFalse(
            names.intersection(
                {"browser", "password", "mfa_totp_secret", "mfa_backup_codes"}
            )
        )
        self.user.privilege = 2
        self.user.save(update_fields=["privilege"])
        self.assertEqual(self.user.history.first().privilege, 2)

    @override_settings(GMAIL_API_ENABLED=False)
    @patch("alcpt.email.send_alcpt_mail", return_value=0)
    def test_delivery_failure_keeps_previous_verification(self, send):
        old = issue_token(self.user, "verify", self.user.email)
        self.assertFalse(email_verified(self.user, self.user.email))
        self.assertIsNotNone(inspect_token(old, "verify"))
        self.assertFalse(self.user.email_tokens.filter(kind="pending_verify").exists())
        send.return_value = 1
        self.assertTrue(email_verified(self.user, self.user.email))
        self.assertIsNone(inspect_token(old, "verify"))

    def test_monitoring_drops_content(self):
        event = {
            "request": {"url": "private"},
            "exception": {
                "values": [
                    {
                        "type": "ValueError",
                        "value": "private",
                        "stacktrace": {
                            "frames": [
                                {"function": "send", "vars": {"token": "private"}}
                            ]
                        },
                    }
                ]
            },
        }
        clean = location_only(event, {})
        self.assertNotIn("private", str(clean))
        self.assertIn("send", str(clean))

    def test_login_limit_does_not_lock_whole_class(self):
        other = User.objects.create_user(reg_id="other", password="example")

        def attempt(user, password):
            req = RequestFactory().post("/login", {"reg_id": user.reg_id})
            return auth.authenticate(req, username=user.reg_id, password=password)

        for _ in range(5):
            self.assertIsNone(attempt(self.user, "incorrect"))
        self.assertIsNone(attempt(self.user, "example"))
        self.assertEqual(attempt(other, "example"), other)


class ImageStorageTests(TransactionTestCase):
    # FileResponse.close() sends request_finished. Keep this stream-only check
    # outside the database transaction shared by the account tests.
    def test_image_stream_reused(self):
        buf = BytesIO()
        Image.new("RGB", (3, 3)).save(buf, "PNG")
        data = buf.getvalue()
        field = Mock()
        field.storage.open.return_value = BytesIO(data)
        result = _stored_image(field, "/default")
        self.assertEqual(b"".join(result.streaming_content), data)
        result.close()
        self.assertTrue(field.storage.open.return_value.closed)
        field.storage.open.assert_called_once()

    def test_storage_failure_falls_back(self):
        field = Mock()
        field.storage.open.side_effect = ClientError(
            {"Error": {"Code": "503"}}, "GetObject"
        )
        self.assertEqual(_stored_image(field, "/default").url, "/default")
