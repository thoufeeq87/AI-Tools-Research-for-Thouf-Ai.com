from django.contrib import admin

from .models import AITool, Draft


@admin.register(AITool)
class AIToolAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "website", "price_tier", "affiliate_pay_rate",
                    "time_frame", "blog_post", "affiliate_application",
                    "tier_used", "price_paid", "easy_to_use", "worth_the_price", "saves_time_or_money")
    list_filter = ("price_tier", "affiliate_application", "easy_to_use", "worth_the_price", "saves_time_or_money")
    search_fields = ("name", "features", "website", "blog_post")


@admin.register(Draft)
class DraftAdmin(admin.ModelAdmin):
    list_display = ("__str__", "updated_at")
