import io
import tempfile
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image

from .services import ocr
from .services.llm_providers import LabelImage


class OcrBudgetTests(SimpleTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        patcher = mock.patch.multiple(ocr, SLOT_DIR=self.directory.name, MAX_CONCURRENT=1)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_busy_slot_skips_immediately_and_is_released(self):
        with ocr._slot() as acquired:
            self.assertTrue(acquired)
            with ocr._slot() as concurrent:
                self.assertFalse(concurrent)
            with mock.patch.object(ocr, "ocr_available", return_value=True), mock.patch.object(ocr, "_recognize") as recognize:
                self.assertIsNone(ocr.recognize([]))
                recognize.assert_not_called()
        with ocr._slot() as released:
            self.assertTrue(released)

    def test_unwritable_slot_directory_skips(self):
        with mock.patch("builtins.open", side_effect=PermissionError("read-only")):
            with ocr._slot() as acquired:
                self.assertFalse(acquired)

    @mock.patch.object(ocr, "ocr_available", return_value=True)
    def test_timeout_and_tesseract_failure_release_slot(self, _available):
        for error in (RuntimeError("timeout"), OSError("unavailable")):
            with mock.patch.object(ocr, "_recognize", side_effect=error):
                self.assertIsNone(ocr.recognize([]))
            with ocr._slot() as released:
                self.assertTrue(released)

    def test_deadline_is_shared_by_all_photos(self):
        buffer = io.BytesIO()
        Image.new("RGB", (2000, 100)).save(buffer, format="JPEG")
        photo = LabelImage(data=buffer.getvalue(), media_type="image/jpeg")
        data = {"text": ["Ingredients"], "conf": [95], "block_num": [1], "par_num": [1], "line_num": [1]}
        with mock.patch("pytesseract.image_to_data", return_value=data) as recognize, mock.patch.object(ocr.time, "monotonic", side_effect=[10, 12.8]):
            self.assertIsNone(ocr._recognize([photo, photo], deadline=13))
        self.assertEqual(recognize.call_count, 1)
        self.assertEqual(recognize.call_args.kwargs["timeout"], 3)

    @mock.patch.object(ocr, "ocr_available", return_value=False)
    @mock.patch.object(ocr, "_recognize")
    def test_missing_binary_skips(self, recognize, _available):
        self.assertIsNone(ocr.recognize([]))
        recognize.assert_not_called()
