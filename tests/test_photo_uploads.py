import os
import tempfile
import unittest
from io import BytesIO

from werkzeug.datastructures import FileStorage

from pkg.utils.files import save_photo


class PhotoUploadTests(unittest.TestCase):
    def test_invalid_image_is_reported_and_removed_from_disk(self):
        with tempfile.TemporaryDirectory() as instance_path:
            upload = FileStorage(stream=BytesIO(b'not an image'), filename='photo.jpg')

            with self.assertRaisesRegex(ValueError, 'could not be decoded'):
                save_photo(upload, instance_path)

            photo_dir = os.path.join(instance_path, 'uploads', 'photos')
            self.assertEqual(os.listdir(photo_dir), [])


if __name__ == '__main__':
    unittest.main()
