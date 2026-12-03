"""Forms for Recruiter/Manager Job Posting and Study Plan creation."""
from django import forms
from django.utils import timezone

from .models import JobPosting


class JobPostingForm(forms.ModelForm):
    class Meta:
        model = JobPosting
        fields = [
            "title",
            "organization",
            "job_type",
            "location",
            "experience_level",
            "closing_date",
            "description",
        ]
        widgets = {
            "closing_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control glass-input")
        self.fields["job_type"].widget.attrs["class"] = "form-select glass-input"

    def clean_closing_date(self):
        dt = self.cleaned_data.get("closing_date")
        if dt and dt < timezone.localdate():
            raise forms.ValidationError("Closing date cannot be in the past.")
        return dt
