from django import forms
from django.utils import timezone
from .models import Job, JobBoard, JobRating, Invitation


class JobForm(forms.ModelForm):
    jobboard = forms.ModelChoiceField(
        label="Job Board",
        empty_label="Select a job board…",
        queryset=JobBoard.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"})
    )

    class Meta:
        model = Job
        fields = ["jobboard", "title", "description", "deadline", "status"]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Job title"}
            ),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "placeholder": "Job description"}
            ),
            "deadline": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"}
            ),
            "status": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields["jobboard"].queryset = JobBoard.objects.filter(
                memberships__user=user,
                memberships__is_active=True
            ).distinct()

    def clean_deadline(self):
        deadline = self.cleaned_data.get("deadline")
        if deadline and deadline < timezone.now():
            raise forms.ValidationError("Deadline must be in the future.")
        return deadline


class JobRatingForm(forms.ModelForm):
    class Meta:
        model = JobRating
        fields = ["score"]
        widgets = {"score": forms.HiddenInput()}


class InviteMembersForm(forms.Form):
    emails = forms.CharField(
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Enter emails separated by commas or new lines"
            }
        ),
        label="Invite Members",
    )

    def clean_emails(self):
        data = self.cleaned_data["emails"]
        emails = [e.strip().lower() for e in data.replace("\n", ",").split(",") if e.strip()]
        if not emails:
            raise forms.ValidationError("Please enter at least one valid email.")
        invalid_emails = [e for e in emails if "@" not in e]
        if invalid_emails:
            raise forms.ValidationError(f"Invalid email(s): {', '.join(invalid_emails)}")
        return emails


class InvitationForm(forms.ModelForm):
    emails = forms.CharField(
        label="Invite members",
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Enter one or more emails, separated by commas or new lines"
            }
        ),
        help_text="You can invite multiple people at once."
    )

    class Meta:
        model = Invitation
        fields = []

    def clean_emails(self):
        raw_emails = self.cleaned_data["emails"]
        emails = [
            e.strip().lower()
            for e in raw_emails.replace(",", "\n").splitlines()
            if e.strip()
        ]
        if not emails:
            raise forms.ValidationError("Please enter at least one email address.")
        return emails
