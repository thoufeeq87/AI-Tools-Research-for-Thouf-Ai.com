from django import forms

from .models import AITool

INPUT = "w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"


class AIToolForm(forms.ModelForm):
    class Meta:
        model = AITool
        fields = [
            "name", "features", "manual_vs_ai", "website", "price_tier",
            "affiliate_pay_rate", "time_frame", "blog_post", "affiliate_application",
            "tier_used", "price_paid", "task_tested", "media_link",
            "easy_to_use", "worth_the_price", "saves_time_or_money", "verdict",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": INPUT, "autofocus": True}),
            "features": forms.Textarea(attrs={"class": INPUT, "rows": 3}),
            "manual_vs_ai": forms.Textarea(attrs={"class": INPUT, "rows": 3,
                "placeholder": "Time, cost, quality: manual way vs this tool"}),
            "website": forms.TextInput(attrs={"class": INPUT, "placeholder": "example.com"}),
            "price_tier": forms.TextInput(attrs={"class": INPUT, "list": "price-tiers",
                "placeholder": "e.g. USD39, USD49 (or Free, Freemium, Low, Mid, Premium)"}),
            "affiliate_pay_rate": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. 30% recurring"}),
            "time_frame": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. 12 months"}),
            "blog_post": forms.TextInput(attrs={"class": INPUT, "placeholder": "Link or status, e.g. Draft"}),
            "affiliate_application": forms.RadioSelect(),
            "tier_used": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. Pro"}),
            "price_paid": forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. USD39 or Free"}),
            "task_tested": forms.Textarea(attrs={"class": INPUT, "rows": 2,
                "placeholder": "What did you try with it?"}),
            "media_link": forms.TextInput(attrs={"class": INPUT, "placeholder": "Link to screenshot or video"}),
            "easy_to_use": forms.RadioSelect(),
            "worth_the_price": forms.RadioSelect(),
            "saves_time_or_money": forms.RadioSelect(),
            "verdict": forms.Textarea(attrs={"class": INPUT, "rows": 3}),
        }

    CHECKS = ("easy_to_use", "worth_the_price", "saves_time_or_money")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.CHECKS:  # drop the "---------" blank option
            self.fields[name].choices = [c for c in self.fields[name].choices if c[0]]

    def full_clean(self):
        # Add https:// before URLField validation runs.
        if self.is_bound:
            data = self.data.copy()
            for name in ("website", "media_link"):
                key = self.add_prefix(name)
                val = (data.get(key) or "").strip()
                if val and "://" not in val:
                    data[key] = "https://" + val
            self.data = data
        super().full_clean()
