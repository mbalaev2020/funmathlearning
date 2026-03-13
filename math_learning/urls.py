from django.contrib import admin
from django.urls import include, path, re_path
from gamification.views import dashboard_page
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from core.forms import StyledAuthenticationForm
from core.static_views import serve_app_static
from core.views_auth import RoleAwareLoginView

urlpatterns = [
    # Core site (home, grades, register shim, per-role register, link-child)
    path("", include("core.urls")),
    # Portals (student/teacher/parent dashboards)
    path("portal/", include(("portals.urls", "portals"), namespace="portals")),
    # Built-in auth (so /accounts/login and /accounts/logout also work)
    path(
        "accounts/login/",
        RoleAwareLoginView.as_view(template_name="core/login.html", authentication_form=StyledAuthenticationForm),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(next_page="/"), name="logout"),
    path("accounts/", include("django.contrib.auth.urls")),
    # Apps used by header links
    path("practice/", include(("practice.urls", "practice"), namespace="practice")),
    path("assessments/", include(("assessments.urls", "assessments"), namespace="assessments")),
    path("gamification/", include(("gamification.urls", "gamification"), namespace="gamification")),
    # Alias so {% url 'gamification-page' %} resolves
    path("gamification/page/", dashboard_page, name="gamification-page"),
    # Curriculum (namespaced so grade_detail template can link standards)
    path("curriculum/", include(("curriculum.urls", "curriculum"), namespace="curriculum")),
    # Admin
    path("admin/", admin.site.urls),
    re_path(r"^static/(?P<path>.*)$", serve_app_static),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
