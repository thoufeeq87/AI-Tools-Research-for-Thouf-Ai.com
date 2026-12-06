import json

from django.contrib import messages
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import AIToolForm
from .models import AITool, Draft, ToolMedia
from .uploads import ACCEPT, save_uploads, validate_uploads

DRAFT_PK = 1

# {WEBSITE} and {NAME} are replaced in the browser with the form's values.
PROMPTS = {
    "features": """Visit this website: {WEBSITE}

Read the site (homepage, features and pricing pages) and give me a simple, short list of the tool's main features.

Rules:
- 5 to 8 bullet points
- Each bullet max 10 words, plain language, no marketing hype
- Only include features actually stated on the website; do not guess
- Output only the bullet list, no intro or conclusion""",
    "manual_vs_ai": """Visit this website: {WEBSITE}

The tool is called "{NAME}". Compare doing its main job the manual way versus using this tool.

Cover exactly three points, one short line each:
- Time: manual vs with the tool
- Cost: manual vs with the tool (use pricing from the site)
- Quality: manual vs with the tool

Rules:
- Plain language, max 15 words per line
- Base the tool side on what the website states; mark any estimate as "approx."
- Output only the three lines, no intro or conclusion""",
}


def tool_create(request):
    draft = None
    if request.method == "POST":
        form = AIToolForm(request.POST)
        uploads, upload_errors = validate_uploads(request.FILES.getlist("files"))
        if form.is_valid() and not upload_errors:
            tool = form.save()
            save_uploads(tool, uploads)
            Draft.objects.filter(pk=DRAFT_PK).delete()
            messages.success(request, f"Saved #{tool.pk}: {tool.name}")
            return redirect("tool_create")
    else:
        upload_errors = []
        draft = Draft.objects.filter(pk=DRAFT_PK).first()
        initial = {"affiliate_application": AITool.Application.NO}
        if draft:
            initial.update({k: v for k, v in draft.data.items() if k in AIToolForm.base_fields})
        form = AIToolForm(initial=initial)
    return render(request, "tools/tool_form.html", {
        "form": form,
        "price_tiers": AITool.PRICE_TIER_PRESETS,
        "prompts": PROMPTS,
        "draft_restored": draft is not None,
        "upload_errors": upload_errors,
        "accept": ACCEPT,
    })


def tool_edit(request, pk):
    tool = get_object_or_404(AITool, pk=pk)
    form = AIToolForm(request.POST or None, instance=tool)
    upload_errors = []
    if request.method == "POST":
        uploads, upload_errors = validate_uploads(request.FILES.getlist("files"))
    if request.method == "POST" and form.is_valid() and not upload_errors:
        form.save()
        ids = [i for i in request.POST.getlist("delete_media") if i.isdigit()]
        for m in tool.media.filter(pk__in=ids):
            m.delete()
        save_uploads(tool, uploads)
        messages.success(request, f"Updated #{tool.pk}: {tool.name}")
        return redirect("tool_list")
    return render(request, "tools/tool_form.html", {
        "form": form,
        "tool": tool,  # presence of `tool` switches the template to edit mode (no draft)
        "price_tiers": AITool.PRICE_TIER_PRESETS,
        "prompts": PROMPTS,
        "upload_errors": upload_errors,
        "accept": ACCEPT,
        "media_items": tool.media.all(),
    })


@require_POST
def draft_save(request):
    try:
        raw = json.loads(request.body)
    except ValueError:
        return JsonResponse({"ok": False}, status=400)
    data = {k: str(raw.get(k, "")) for k in AIToolForm.base_fields}
    Draft.objects.update_or_create(pk=DRAFT_PK, defaults={"data": data})
    return JsonResponse({"ok": True})


@require_POST
def draft_clear(request):
    Draft.objects.filter(pk=DRAFT_PK).delete()
    return JsonResponse({"ok": True})


def tool_list(request):
    return render(request, "tools/tool_list.html", {"tools": AITool.objects.annotate(media_count=Count("media"))})
