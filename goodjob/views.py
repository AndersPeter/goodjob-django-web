from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponseForbidden, HttpResponseRedirect, HttpResponseBadRequest
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.utils import timezone
from django.urls import reverse
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Prefetch
from django.shortcuts import render

from .models import JobBoard, Job, Membership, JobRating, JobComment, JobAssignment, Invitation
from .forms import JobForm, InviteMembersForm

User = get_user_model()

# Core features - index, create_job, create_jobboard, delete and edit

#Index
def index(request):
    user_memberships = {} #user membership dict
    user_ratings_dict = {} #user ratings dict

    # Create access to user memberships
    if request.user.is_authenticated:
        memberships = Membership.objects.filter(user=request.user)
        user_memberships = {m.jobboard_id: m for m in memberships}

    # Prefetch jobs and assignees
    job_prefetch = Prefetch("jobs", queryset=Job.objects.prefetch_related("assignees"))
    jobboards = JobBoard.objects.prefetch_related(
        job_prefetch,
        "memberships__user"
    ).order_by("id")

    # For rating -> collect all job ID
    job_ids = [
        job.id
        for board in jobboards
        for job in board.jobs.all()
    ]

    # Preload current user's ratings for the jobs from above
    if request.user.is_authenticated and job_ids:
        ratings = JobRating.objects.filter(job_id__in=job_ids, rater=request.user)
        user_ratings_dict = {r.job_id: r.score for r in ratings}

    # Attach membershios, assignes and ratings to the boards and jobs
    for board in jobboards:
        # List of users
        board.memberships_list = [m.user for m in board.memberships.all()]

        # Current user's membership in the board
        board.current_user_membership = user_memberships.get(board.id)

        for job in board.jobs.all():
            job.assigned_users_list = list(job.assignees.all())
            job.user_rating = user_ratings_dict.get(job.id, 0)

    #Return render the view
    return render(
        request,
        "goodjob/index.html",
        #attach the jobboard and the status choices
        {
            "jobboards": jobboards,
            "status_choices": Job.STATUS_CHOICES,
        }
    )

#Create Jobboard
@login_required
def create_jobboard(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip() #strip 

        if not name:
            return render(
                request,
                "goodjob/create_jobboard.html",
                {"error": "Board name is required."},
            )

        board = JobBoard.objects.create(
            name=name,
            created_by=request.user,
        )

        return redirect("index")

    return render(request, "goodjob/create_jobboard.html")


@login_required
def delete_jobboard(request, board_id):
    board = get_object_or_404(JobBoard, id=board_id)

    if not (
        board.created_by == request.user
        or board.is_admin(request.user)
    ):
        return HttpResponseForbidden()

    if request.method == "POST":
        board.delete()
        return redirect("profile")

    return redirect("profile", user_id=request.user.id)


@login_required
def create_job(request):
    jobboard_id = request.GET.get("jobboard")
    selected_board = None

    initial_data = {}
    if jobboard_id:
        try:
            selected_board = JobBoard.objects.get(pk=jobboard_id)
            initial_data["jobboard"] = selected_board
        except JobBoard.DoesNotExist:
            pass

    if request.method == "POST":
        form = JobForm(request.POST, user=request.user)
        if form.is_valid():
            job = form.save(commit=False)
            job.created_by = request.user
            job.save()
            form.save_m2m()
            return redirect("index")
    else:
        form = JobForm(user=request.user, initial=initial_data)

    return render(
        request,
        "goodjob/create_job.html",
        {"form": form, "selected_board": selected_board}
    )

@login_required
def delete_job(request, job_id):
    job = get_object_or_404(
        Job.objects.select_related("jobboard"),
        id=job_id
    )

    board = job.jobboard

    if not (
        board.created_by == request.user
        or board.is_admin(request.user)
    ):
        return HttpResponseForbidden("You are not allowed to delete this job.")

    if request.method == "POST":
        job.delete()
        messages.success(request, "Job deleted.")
        return redirect("profile")

    return redirect("profile")

@login_required
def edit_job(request, job_id):
    job = get_object_or_404(Job, pk=job_id)

    board_membership = Membership.objects.filter(
        user=request.user,
        jobboard=job.jobboard,
        is_active=True
    ).first()
    if not (job.created_by == request.user or (board_membership and board_membership.role == "admin")):
        return HttpResponseForbidden("You do not have permission to edit this job.")

    if request.method == "POST":
        form = JobForm(request.POST, instance=job, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Job updated successfully.")
            return redirect("profile")
    else:
        form = JobForm(instance=job, user=request.user)

    return render(request, "goodjob/edit_job.html", {
        "form": form,
        "job": job
    })


# Social actions: status, rate, comment
@login_required
def update_job_status(request, job_id):
    job = get_object_or_404(Job, pk=job_id)

    if not Membership.objects.filter(user=request.user, jobboard=job.jobboard, is_active=True).exists():
        return HttpResponseForbidden("You are not a member of this jobboard")

    if request.method == "POST":
        status = request.POST.get("status")
        if status in dict(Job.STATUS_CHOICES):
            job.status = status
            job.save()
            return JsonResponse({"success": True, "status_display": job.get_status_display()})
        return JsonResponse({"success": False, "error": "Invalid status"}, status=400)

    return JsonResponse({"success": False, "error": "Invalid request"}, status=400)


@login_required
def rate_job(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if request.user != job.created_by:
        return HttpResponseForbidden("Only the job author can rate this job.")

    rating, _ = JobRating.objects.get_or_create(job=job, rater=request.user)

    if request.method == "POST":
        try:
            score = int(request.POST.get("score", 0))
        except ValueError:
            return JsonResponse({"success": False, "error": "Invalid score"}, status=400)

        if 1 <= score <= 5:
            rating.score = score
            rating.save()
            return JsonResponse({"success": True, "score": score})
        return JsonResponse({"success": False, "error": "Score must be 1–5"}, status=400)

    return JsonResponse({"success": False, "error": "Invalid request"}, status=400)


@login_required
def comment_job(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if not (job.created_by == request.user or request.user in job.assignees.all()):
        return HttpResponseForbidden("You cannot comment on this job.")

    if request.method == "POST":
        JobComment.objects.create(
            job=job,
            user=request.user,
            content=request.POST.get("content", "").strip()
        )
        return redirect("comment_job", job_id=job.id)

    comments_qs = JobComment.objects.filter(job=job).select_related("user").order_by("-created_at")
    paginator = Paginator(comments_qs, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, "goodjob/comment.html", {
        "job": job,
        "page_obj": page_obj,
    })


# User management: login/logout/register

def login_view(request):
    if request.method == "POST":
        username = request.POST["username"]
        password = request.POST["password"]
        user = authenticate(request, username=username, password=password)

        if user:
            login(request, user)
            return HttpResponseRedirect(reverse("index"))
        return render(request, "goodjob/login.html", {"message": "Invalid username and/or password."})
    return render(request, "goodjob/login.html")


def logout_view(request):
    logout(request)
    return HttpResponseRedirect(reverse("index"))


def register(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]
        password = request.POST["password"]
        confirmation = request.POST["confirmation"]

        if password != confirmation:
            return render(request, "goodjob/register.html", {"message": "Passwords must match."})

        try:
            user = User.objects.create_user(username, email, password)
            user.save()
        except IntegrityError:
            return render(request, "goodjob/register.html", {"message": "Username already taken."})

        login(request, user)
        return HttpResponseRedirect(reverse("index"))
    return render(request, "goodjob/register.html")


# Job detail & assignment
@login_required
def job_detail(request, job_id):
    job = get_object_or_404(Job.objects.prefetch_related("assignees", "jobboard__memberships__user"), id=job_id)
    board = job.jobboard

    membership = Membership.objects.filter(user=request.user, jobboard=board).first()
    is_admin = (membership and membership.role == "admin") or request.user == board.created_by

    if request.method == "POST" and is_admin:
        user_id = request.POST.get("user_id")
        user_to_assign = get_object_or_404(User, id=user_id)
        job.assignees.add(user_to_assign)
        return redirect("job_detail", job_id=job.id)

    board_members = [m.user for m in board.memberships.all()]
    assigned_users = job.assignees.all()

    return render(request, "goodjob/job_detail.html", {
        "job": job,
        "is_admin": is_admin,
        "board_members": board_members,
        "assigned_users": assigned_users,
    })


@login_required
def assign_user_to_job(request, job_id):
    if request.method != "POST":
        return HttpResponseBadRequest("Invalid method")

    job = get_object_or_404(Job, pk=job_id)
    user_id = request.POST.get("user_id")

    if not user_id:
        return redirect("index")

    user = get_object_or_404(User, pk=user_id)

    if not Membership.objects.filter(
        user=user,
        jobboard=job.jobboard,
        is_active=True
    ).exists():
        return HttpResponseBadRequest("User not member of this board")

    JobAssignment.objects.get_or_create(
        job=job,
        user=user
    )

    return redirect("index")

@login_required
def remove_user_from_job(request, job_id, user_id):
    job = get_object_or_404(Job, id=job_id)
    board_membership = Membership.objects.filter(user=request.user, jobboard=job.jobboard).first()
    if board_membership is None or board_membership.role != "admin":
        return redirect("index")

    JobAssignment.objects.filter(job=job, user_id=user_id).delete()
    return redirect("index")


@login_required
def choose_invite_board(request):

    boards = JobBoard.objects.filter(
        memberships__user=request.user,
        memberships__role="admin",
        memberships__is_active=True
    ).distinct()

    return render(request, "goodjob/choose_invite_board.html", {"boards": boards})


@login_required
def invite_to_board(request, board_id):

    board = get_object_or_404(JobBoard, id=board_id)

    membership = board.memberships.filter(
        user=request.user,
        role="admin",
        is_active=True
    ).first()
    if not membership:
        return redirect("index")

    if request.method == "POST":
        form = InviteMembersForm(request.POST)
        if form.is_valid():
            for email in form.cleaned_data["emails"]:
                invitation, created = Invitation.objects.get_or_create(
                    jobboard=board,
                    email=email,
                    invited_by=request.user,
                    accepted_at__isnull=True
                )

                invite_url = settings.SITE_URL + reverse("accept_invitation", args=[invitation.token])

                send_mail(
                    subject=f"You’re invited to join '{board.name}' on Good Job",
                    message=(
                        f"Hello,\n\n"
                        f"{request.user.username} has invited you to join the job board "
                        f"'{board.name}' on Good Job.\n\n"
                        f"Click the link below to accept:\n{invite_url}\n\n"
                        f"If you don’t have an account, you’ll be asked to register first."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email],
                )

            return redirect("index")
    else:
        form = InviteMembersForm()

    return render(request, "goodjob/invite_members.html", {"form": form, "board": board})


@login_required
def accept_invitation(request, token):

    invitation = get_object_or_404(
        Invitation,
        token=token,
        accepted_at__isnull=True
    )

    Membership.objects.get_or_create(
        user=request.user,
        jobboard=invitation.jobboard,
        defaults={"role": "member", "is_active": True}
    )

    invitation.accepted_at = timezone.now()
    invitation.save()

    return redirect("index")

#Profile
@login_required
def profile(request):
    user_profile = request.user

    boards = (
        JobBoard.objects
        .filter(memberships__user=user_profile)
        .prefetch_related("memberships__user", "jobs")
        .distinct()
    )

    for board in boards:
        board.member_count = board.memberships.count()
        board.jobs_done_count = board.jobs.filter(status="done").count()
        board.jobs_open_count = board.jobs.exclude(status="done").count()
        board.can_delete = board.created_by == user_profile or board.is_admin(user_profile)
        board.pending_invitations = board.invitations.filter(accepted_at__isnull=True)

    assigned_jobs = Job.objects.filter(assignees=user_profile).select_related("jobboard")

    manageable_jobs = []
    for job in assigned_jobs:
        board = job.jobboard
        job.can_delete = board.created_by == user_profile or board.is_admin(user_profile)
        if job.can_delete:
            manageable_jobs.append(job)

    return render(request, "goodjob/profile.html", {
        "user_profile": user_profile,
        "boards": boards,
        "assigned_jobs": assigned_jobs,
        "manageable_jobs": manageable_jobs,
    })