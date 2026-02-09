from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, JobBoard, Membership, Invitation, Job, JobAssignment, JobRating, JobComment

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    filter_horizontal = ("jobboards",)

@admin.register(JobBoard)
class JobBoardAdmin(admin.ModelAdmin):
    list_display = ("name", "created_by", "created_at")
    filter_horizontal = ("members",)

@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "jobboard",
        "created_by",
        "assigned_users",
        "created_at",
        "deadline",
        "status",
    )

    list_filter = ("status", "jobboard")
    filter_horizontal = ("assignees",)
    search_fields = ("title", "description", "created_by__username")

    def assigned_users(self, obj):
        return ", ".join(
            assignment.user.username
            for assignment in obj.jobassignment_set.select_related("user")
        )

    assigned_users.short_description = "Assigned users"


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "jobboard", "role", "joined_at", "is_active")
    list_filter = ("role", "is_active")

@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "jobboard", "invited_by", "created_at")


@admin.register(JobAssignment)
class JobAssignmentAdmin(admin.ModelAdmin):
    list_display = ("job", "user")


@admin.register(JobComment)
class JobCommentAdmin(admin.ModelAdmin):
    list_display = ("job", "user", "content", "created_at")
    search_fields = ("user__username", "job" "comment")


@admin.register(JobRating)
class JobRatingAdmin(admin.ModelAdmin):
    list_display = ("job", "rater", "score", "updated_at")
    list_filter = ("score", "job")
    search_fields = ("job__title", "rater__username")
    readonly_fields = ("created_at",) 