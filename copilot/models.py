from django.db import models


class Shop(models.Model):
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=50)
    city = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.name} ({self.city})"


class GenerationLog(models.Model):
    STATUS_CHOICES = [("draft", "Brouillon"), ("validated", "Validé")]

    shop = models.ForeignKey(Shop, on_delete=models.CASCADE)
    input_text = models.TextField()
    generated_json = models.JSONField()          # what the AI produced
    validated_json = models.JSONField(null=True, blank=True)  # what the merchant approved
    warnings = models.JSONField(default=list)
    invented = models.JSONField(default=list)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="draft")
    model_name = models.CharField(max_length=50)
    prompt_version = models.CharField(max_length=30)
    latency_s = models.FloatField(null=True)
    input_tokens = models.IntegerField(null=True)
    output_tokens = models.IntegerField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    validated_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"#{self.pk} {self.shop.name} [{self.status}]"