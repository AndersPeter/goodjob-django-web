
from django.urls import path
from goodjob import views

urlpatterns = [

    path("", views.index, name="index"),
    path("login", views.login_view, name="login"),
    path("logout", views.logout_view, name="logout"),
    path("register", views.register, name="register"),
    path("job/<int:job_id>/comments/", views.comment_job, name="comment_job"),
    path("boards/create/", views.create_jobboard, name="create_jobboard"),
    path("jobs/create/", views.create_job, name="create_job"),
    path("jobs/<int:job_id>/status/", views.update_job_status, name="update_job_status"),
    path("jobs/<int:job_id>/rate/", views.rate_job, name="rate_job"),
    path("profile/", views.profile, name="profile"),
    path("job/<int:job_id>/assign/", views.assign_user_to_job, name="assign_user_to_job"),
    path("job/<int:job_id>/assign/<int:user_id>/remove/", views.remove_user_from_job, name="remove_user_from_job"),
    path("jobboards/invite/", views.choose_invite_board, name="choose_invite_board"),
    path("jobboard/<int:board_id>/invite/", views.invite_to_board, name="invite_to_board"),
    path("invite/accept/<uuid:token>/", views.accept_invitation, name="accept_invitation"),
    path("boards/<int:board_id>/delete/", views.delete_jobboard, name="delete_jobboard"),
    path("jobs/<int:job_id>/delete/", views.delete_job, name="delete_job"),
    path('job/<int:job_id>/edit/', views.edit_job, name='edit_job'),

]





