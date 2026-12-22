import logging

from django.conf import settings
from django.contrib import messages
from django.db import DatabaseError
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import ContactSubmissionForm

logger = logging.getLogger(__name__)


def _email_contact_inquiry(form):
    data = form.cleaned_data
    inquiry_type = dict(form.fields["inquiry_type"].choices).get(data["inquiry_type"], data["inquiry_type"])
    message_body = "\n".join(
        [
            f"Name: {data['full_name']}",
            f"Organization: {data['organization'] or 'Not provided'}",
            f"Email: {data['email']}",
            f"Inquiry type: {inquiry_type}",
            "",
            "Message:",
            data["message"],
        ]
    )
    sent_count = send_mail(
        subject=f"Korva Global Corporation inquiry: {inquiry_type}",
        message=message_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[settings.CONTACT_RECIPIENT_EMAIL],
        fail_silently=False,
        reply_to=[data["email"]],
    )
    if sent_count != 1:
        raise RuntimeError("Inquiry email backend did not confirm delivery.")


def home(request):
    if request.method == "POST":
        form = ContactSubmissionForm(request.POST)
        if form.is_valid():
            # Quietly accept honeypot submissions without storing them.
            if not form.cleaned_data.get("website"):
                try:
                    submission = form.save()
                except DatabaseError:
                    logger.exception("Unable to store contact inquiry; attempting email-only delivery.")
                    try:
                        _email_contact_inquiry(form)
                    except Exception:
                        logger.exception("Unable to email contact inquiry after database failure.")
                        messages.error(
                            request,
                            "We couldn't submit your inquiry right now. Please email hello@korvacorp.com directly.",
                        )
                        return render(request, "index.html", {"contact_form": form}, status=503)
                    messages.success(
                        request,
                        "Thank you. Your inquiry was emailed to our team; database storage is temporarily unavailable.",
                    )
                    return redirect(f"{reverse('home')}#contact")

                try:
                    _email_contact_inquiry(form)
                except Exception:
                    logger.exception("Unable to email contact inquiry %s", submission.pk)
                    messages.error(
                        request,
                        "Your inquiry was saved, but we couldn't email it right now. Please email hello@korvacorp.com directly.",
                    )
                else:
                    messages.success(request, "Thank you. Your inquiry has been received.")
            else:
                messages.success(request, "Thank you. Your inquiry has been received.")
            return redirect(f"{reverse('home')}#contact")
    else:
        form = ContactSubmissionForm()

    return render(request, "index.html", {"contact_form": form})


def privacy_policy(request):
    return render(request, "core/privacy_policy.html")


def terms_of_use(request):
    return render(request, "core/terms_of_use.html")


def page_not_found(request, exception):
    return render(request, "core/404.html", status=404)


def server_error(request):
    return render(request, "core/500.html", status=500)
