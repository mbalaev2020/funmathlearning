from django.conf import settings
from django.db import models
from django.utils.text import slugify

class Grade(models.Model):
    level = models.PositiveSmallIntegerField(unique=True)   # 3-8, 10(SHSAT), 11(SAT)

    class Meta:
        ordering = ["level"]

    def __str__(self):

        # turn grades 10 and 11 to SHSAT and SAT
        special_names = {
            10: "SHSAT",
            11: "SAT",
        }
        return special_names.get(self.level, f"Grade {self.level}")


class Domain(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name="domains")
    name  = models.CharField(max_length=100)
    slug  = models.SlugField(max_length=120, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=00)

    class Meta:
        unique_together = ("grade", "name")
        ordering = ["grade__level", "sort_order", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:120]
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.grade} – {self.name}"


class Standard(models.Model):
    domain      = models.ForeignKey(Domain, on_delete=models.CASCADE, related_name="standards")
    code        = models.CharField(max_length=20, unique=True)
    description = models.TextField()

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.code


class Lesson(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True)               # or RichText in future
    attachment = models.FileField(upload_to="lessons/", blank=True, null=True)
    standard = models.ForeignKey(Standard, on_delete=models.CASCADE, related_name="lessons")
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.title



class UserLessonProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="user_progress")
    completed_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "lesson")


class Topic(models.Model):
    standard = models.ForeignKey(Standard, on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=255)
    description = models.TextField()
    source_id = models.CharField(max_length=20, blank=True, null=True)  # NEW

    class Meta:
        unique_together = ("standard", "title")
