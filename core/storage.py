"""
Storage backend for non-image uploads (PDFs, ebooks, audio, video,
presentations — anything a community member might submit to the library).

Why this exists
----------------
Cloudinary's default storage backend (used for course cover images) uploads
everything as an "image" resource. That works for the upload itself even
for non-image files, but Cloudinary applies stricter public-delivery rules
to non-image files pushed through the image pipeline, which shows up as a
401 Unauthorized when the file is later requested — even though the file
is sitting there and visible in the Cloudinary console. Non-image files
need to be stored as "raw" resources instead.

Why this is lazy
-----------------
`cloudinary_storage.storage` validates Cloudinary credentials the moment
it's imported — not when it's used. If we imported it directly at module
level here, every environment without CLOUDINARY_URL set (local dev, CI, a
fresh clone before configuring the env) would crash on startup. Worse,
Django's migration writer would bake a top-level `import
cloudinary_storage.storage` into the generated migration file itself,
breaking `manage.py migrate` anywhere Cloudinary isn't configured.

This class defers everything: it decides which real backend to use only
when a file is actually opened/saved, and it never imports
cloudinary_storage until that moment. It's marked @deconstructible with no
required constructor args, so Django's migrations reference this stable,
always-importable class rather than the Cloudinary backend directly.
"""

import os

from django.core.files.storage import FileSystemStorage, Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class RawUploadStorage(Storage):
    def __init__(self):
        self._backend = None

    def _get_backend(self):
        if self._backend is None:
            if os.environ.get('CLOUDINARY_URL'):
                from cloudinary_storage.storage import RawMediaCloudinaryStorage
                self._backend = RawMediaCloudinaryStorage()
            else:
                self._backend = FileSystemStorage()
        return self._backend

    def _open(self, name, mode='rb'):
        return self._get_backend()._open(name, mode)

    def _save(self, name, content):
        return self._get_backend()._save(name, content)

    def get_available_name(self, name, max_length=None):
        return self._get_backend().get_available_name(name, max_length=max_length)

    def generate_filename(self, filename):
        return self._get_backend().generate_filename(filename)

    def exists(self, name):
        return self._get_backend().exists(name)

    def delete(self, name):
        return self._get_backend().delete(name)

    def size(self, name):
        return self._get_backend().size(name)

    def url(self, name):
        return self._get_backend().url(name)

    def listdir(self, path):
        return self._get_backend().listdir(path)

    def get_accessed_time(self, name):
        return self._get_backend().get_accessed_time(name)

    def get_created_time(self, name):
        return self._get_backend().get_created_time(name)

    def get_modified_time(self, name):
        return self._get_backend().get_modified_time(name)


raw_upload_storage = RawUploadStorage()
