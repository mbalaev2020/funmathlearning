from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from assessments.models import Test
from .serializers import CategorySerializer, TestProgressSerializer
from .services import (
    TREE_GROWTH_STAGES,
    build_dashboard_payload,
    get_domain_for_user,
    get_domain_queryset_for_user,
    repair_tree_growth,
    get_tree_detail_payload,
    sync_domain_progress,
    update_login_streak,
)


@login_required(login_url="/login/")
def dashboard_page(request):
    tree_preview_enabled = (
        getattr(request.user, "role", "") == "admin"
        or request.user.is_superuser
        or request.user.is_staff
    )
    return render(
        request,
        "gamification/dashboard.html",
        {
            "tree_preview_enabled": tree_preview_enabled,
            "tree_preview_storage_prefix": f"tree-preview:{request.user.pk}:",
            "tree_stage_preview_config": [
                {
                    "index": stage["index"],
                    "key": stage["key"],
                    "label": stage["label"],
                    "min_progress": stage["min_progress"],
                    "requires_completed_lessons": stage["requires_completed_lessons"],
                    "bloom_state": stage["bloom_state"],
                    "bloom_label": stage["bloom_label"],
                    "description": stage["description"],
                }
                for stage in TREE_GROWTH_STAGES
            ],
        },
    )


@login_required(login_url="/login/")
def tree_detail_page(request, grade_level):
    tree_payload = get_tree_detail_payload(request.user, grade_level)
    if tree_payload is None:
        raise Http404("Tree not found for this user.")
    tree_preview_enabled = (
        getattr(request.user, "role", "") == "admin"
        or request.user.is_superuser
        or request.user.is_staff
    )
    return render(
        request,
        "gamification/tree_detail.html",
        {
            "tree_payload": tree_payload,
            "tree_repaired": request.GET.get("tree_repaired") == "1",
            "tree_preview_enabled": tree_preview_enabled,
            "tree_preview_storage_key": f"tree-preview:{request.user.pk}:{grade_level}",
            "tree_stage_preview_config": [
                {
                    "index": stage["index"],
                    "key": stage["key"],
                    "label": stage["label"],
                    "min_progress": stage["min_progress"],
                    "requires_completed_lessons": stage["requires_completed_lessons"],
                    "bloom_state": stage["bloom_state"],
                    "bloom_label": stage["bloom_label"],
                    "description": stage["description"],
                }
                for stage in TREE_GROWTH_STAGES
            ],
        },
    )


@login_required(login_url="/login/")
def repair_tree_growth_view(request, grade_level):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    tree_payload = repair_tree_growth(request.user, grade_level)
    if tree_payload is None:
        raise Http404("Tree not found for this user.")

    redirect_url = reverse("gamification:tree-detail", args=[grade_level])
    return redirect(f"{redirect_url}?tree_repaired=1")


class DashboardAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "status": "success",
            "data": build_dashboard_payload(request.user),
        })


class StreakUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        return Response({
            "status": "success",
            "data": update_login_streak(request.user),
        })


class ProgressUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        category = (request.data.get("category") or "").strip()
        if not category:
            return Response({
                "status": "error",
                "message": "Category is required.",
            }, status=400)

        domain = get_domain_for_user(request.user, category)
        if domain is None:
            return Response({
                "status": "error",
                "message": "Invalid category.",
            }, status=400)

        progress_data = sync_domain_progress(request.user, domain)
        return Response({
            "status": "success",
            "data": {
                "updated_progress": {
                    "category": progress_data["slug"],
                    "percent_complete": progress_data["percent_complete"],
                    "skills_mastered": progress_data["skills_mastered"],
                },
                "new_stage": progress_data["growth_stage"],
            },
        })


class BadgeListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        payload = build_dashboard_payload(request.user)
        return Response({
            "status": "success",
            "data": payload["badges"],
        })


class GardenView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "status": "success",
            "data": [],
        })


class CategoryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        domains = get_domain_queryset_for_user(request.user)
        serialized = CategorySerializer(domains, many=True)
        return Response({
            "status": "success",
            "data": serialized.data,
        })


class TestProgressView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, test_id):
        test = get_object_or_404(Test, pk=test_id)
        serializer = TestProgressSerializer(test, context={"request": request})
        return Response({
            "status": "success",
            "data": serializer.data,
        })


class AllTestProgressAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tests = Test.objects.all()
        progress_data = [
            TestProgressSerializer(test, context={"request": request}).data
            for test in tests
        ]
        return Response({
            "status": "success",
            "data": progress_data,
        })
