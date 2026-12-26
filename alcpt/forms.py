from captcha.fields import CaptchaField
from django import forms

from .models import Achievement, ReportCategory


class CaptchaForm(forms.Form):
    captcha = CaptchaField()


class ReportForm(forms.Form):
    # Both submission views validate within a transaction and hold the category until save.
    category = forms.ModelChoiceField(ReportCategory.objects.select_for_update(), error_messages={
        'required': '請選擇回報分類。', 'invalid_choice': '分類已不存在，請重新選擇。',
    })
    supplement_note = forms.CharField(error_messages={'required': '請填寫回報內容。'})


class AchievementForm(forms.ModelForm):
    trophy = forms.ImageField(required=False)

    class Meta:
        model = Achievement
        fields = ['trophy', 'name', 'key', 'description', 'category', 'point', 'level', 'completion']
