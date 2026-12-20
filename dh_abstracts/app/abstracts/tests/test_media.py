from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from easy_thumbnails.files import get_thumbnailer
from filer.models.imagemodels import Image

from abstracts.models import Conference, ConferenceDocument


class FilerMediaCompatibilityTest(TestCase):
    fixtures = ["test.json"]

    def test_image_upload_and_thumbnail_are_stored_and_reused(self):
        from PIL import Image as PILImage

        from filer.models.filemodels import File

        with TemporaryDirectory() as media_root:
            media_path = Path(media_root)
            storage_fields = [
                File._meta.get_field("file"),
                Image._meta.get_field("file"),
            ]
            storages = {
                storage
                for field in storage_fields
                for storage in (
                    *field.storages.values(),
                    *field.thumbnail_storages.values(),
                )
                if storage.__class__.__name__ == "PublicFileSystemStorage"
            }
            original_settings = {
                storage: (storage.location, storage.base_url) for storage in storages
            }
            try:
                for index, storage in enumerate(storages):
                    storage.location = str(media_path / str(index))
                    storage.base_url = f"/temporary-media/{index}/"

                image_bytes = SimpleUploadedFile(
                    "synthetic.png",
                    self._png_bytes(PILImage),
                    content_type="image/png",
                )
                image = Image.objects.create(
                    file=image_bytes,
                    name="Synthetic image",
                    original_filename="synthetic.png",
                    is_public=True,
                )

                conference = Conference.objects.first()
                link = ConferenceDocument.objects.create(
                    conference=conference,
                    document=image,
                )
                link.refresh_from_db()
                image.refresh_from_db()

                self.assertEqual(link.document_id, image.pk)
                self.assertEqual(link.basename, "synthetic.png")
                self.assertEqual(link.size, len(self._png_bytes(PILImage)))
                self.assertTrue(link.url.startswith("/temporary-media/"))
                self.assertTrue(image.file.storage.exists(image.file.name))
                self.assertEqual((image.width, image.height), (16, 12))

                thumbnailer = get_thumbnailer(image.file)
                thumbnail = thumbnailer.get_thumbnail({"size": (8, 8)})
                thumbnail_path = thumbnail.path
                self.assertTrue(Path(thumbnail_path).is_file())
                self.assertLessEqual(thumbnail.width, 8)
                self.assertLessEqual(thumbnail.height, 8)

                reused_thumbnail = thumbnailer.get_thumbnail(
                    {"size": (8, 8)}, generate=False
                )
                self.assertIsNotNone(reused_thumbnail)
                self.assertEqual(reused_thumbnail.path, thumbnail_path)
            finally:
                for storage, (location, base_url) in original_settings.items():
                    storage.location = location
                    storage.base_url = base_url

    @staticmethod
    def _png_bytes(pil_image):
        from io import BytesIO

        buffer = BytesIO()
        pil_image.new("RGB", (16, 12), color="navy").save(buffer, format="PNG")
        return buffer.getvalue()
