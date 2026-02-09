from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings
import uuid
from django.core.exceptions import ValidationError


class JobBoard(models.Model):
    name = models.CharField(max_length=100)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_boards"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)

        if is_new:
            Membership.objects.create(
                user=self.created_by,
                jobboard=self,
                role="admin",
                is_active=True
            )
    
    def is_admin(self, user):
        return self.memberships.filter(user=user, role="admin").exists()


class Membership(models.Model):
    ROLE_CHOICES = [
        ("admin", "Admin"),
        ("member", "Member"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships"
    )
    jobboard = models.ForeignKey(
        JobBoard,
        on_delete=models.CASCADE,
        related_name="memberships"
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="member")
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    @property
    def is_admin(self):
        return self.role == "admin"

    class Meta:
        unique_together = ("user", "jobboard")

    def __str__(self):
        return f"{self.user.username} in {self.jobboard.name} ({self.role})"



class User(AbstractUser):
    jobboards = models.ManyToManyField(
        JobBoard,
        through="Membership",
        related_name="members"
    )

    def role_for_board(self, jobboard):
        membership = self.memberships.filter(
            jobboard=jobboard,
            is_active=True
        ).first()
        return membership.role if membership else None

    def __str__(self):
        return self.username
    
class Invitation(models.Model):
    jobboard = models.ForeignKey(JobBoard, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField()
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_invitations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Invite {self.email} to {self.jobboard.name} by {self.invited_by.username}"


class Job(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("not_started", "Not Started"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("done", "Done"),
        ("cancelled", "Cancelled"),
        ("0_%", "0 %"),
        ("25_%", "25 %"),
        ("50_%", "50 %"),
        ("75_%", "75 %"),
        ("100_%", "100 %"),
    ]

    jobboard = models.ForeignKey(JobBoard, on_delete=models.CASCADE, related_name="jobs")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_jobs"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    deadline = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="not_started")
    assignees = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="JobAssignment",
        related_name="job_assignments"
    )

    def __str__(self):
        return f"{self.title} [{self.get_status_display()}]"



class JobAssignment(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("job", "user")
        constraints = [
            models.UniqueConstraint(
                fields=["job", "user"],
                name="unique_job_assignment"
            )
        ]

    def clean(self):
        if not Membership.objects.filter(
            user=self.user,
            jobboard=self.job.jobboard,
            is_active=True
        ).exists():
            raise ValidationError(
                "User must be a member of the job board to be assigned."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class JobRating(models.Model):
    job = models.ForeignKey(
        "Job",
        on_delete=models.CASCADE,
        related_name="ratings"
    )
    rater = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="given_ratings"
    )
    score = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.rater.username} rated {self.job.title}: {self.score} stars"


class JobComment(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="job_comments")
    content = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
    
    def __str__(self):
        return f"Comment {self.content} on Jobboard {self.job.title} made by {self.user} on {self.created_at.strftime('%d %b %Y %H:%M:%S')}"
    