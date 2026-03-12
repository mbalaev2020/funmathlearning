import os
import posixpath

from django.contrib.staticfiles import finders
from django.http import Http404
from django.views import static


def serve_app_static(request, path):
    normalized_path = posixpath.normpath(path).lstrip("/")
    absolute_path = finders.find(normalized_path)
    if not absolute_path:
        if path.endswith("/") or not path:
            raise Http404("Directory indexes are not allowed here.")
        raise Http404("'%s' could not be found" % path)
    document_root, final_path = os.path.split(absolute_path)
    return static.serve(request, final_path, document_root=document_root)
