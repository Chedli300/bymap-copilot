from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .guardrails import apply_guardrails
from .llm import generate_proposal
from .models import Shop, GenerationLog


def home(request):
    shops = Shop.objects.all()
    error = None
    if request.method == "POST":
        shop = get_object_or_404(Shop, pk=request.POST["shop"])
        text = request.POST["text"].strip()
        try:
            r = generate_proposal(
                {"name": shop.name, "category": shop.category, "city": shop.city}, text
            )
            g = apply_guardrails(text, r["proposal"])
            log = GenerationLog.objects.create(
                shop=shop,
                input_text=text,
                generated_json=r["proposal"].model_dump(),
                warnings=g["warnings"],
                invented=g["invented"],
                model_name=r["model"],
                prompt_version=r["prompt_version"],
                latency_s=r["latency_s"],
                input_tokens=r["input_tokens"],
                output_tokens=r["output_tokens"],
            )
            return redirect("review", pk=log.pk)
        except Exception as e:
            error = f"Erreur de génération : {e}"
    return render(request, "copilot/home.html", {"shops": shops, "error": error})


def review(request, pk):
    log = get_object_or_404(GenerationLog, pk=pk)
    data = log.validated_json or log.generated_json
    if request.method == "POST" and log.status == "draft":
        offer = data["offer"]
        offer["title"] = request.POST["title"]
        offer["start_date"] = request.POST["start_date"]
        offer["end_date"] = request.POST["end_date"]
        price = request.POST["price"].strip()
        offer["price"] = float(price) if price else None
        offer["conditions"] = [
            c.strip() for c in request.POST["conditions"].splitlines() if c.strip()
        ]
        for lang in ("fr", "ar", "derja"):
            data["texts"][lang] = request.POST[f"text_{lang}"]
        log.validated_json = data
        log.status = "validated"
        log.validated_at = timezone.now()
        log.save()
        return redirect("review", pk=log.pk)
    return render(request, "copilot/review.html", {
        "log": log,
        "data": data,
        "conditions": "\n".join(data["offer"]["conditions"]),
    })