from django import forms
from django.conf import settings

from .models import Department, Squadron, Student


class StudentRegistrationForm(forms.Form):
    department = forms.ModelChoiceField(Department.objects.all())
    squadron = forms.ModelChoiceField(Squadron.objects.all())
    class_year = forms.IntegerField(min_value=1, max_value=200)
    year_level = forms.IntegerField(min_value=1, max_value=4)


class ProfileEditForm(forms.Form):
    stu_id = forms.CharField(required=False, max_length=50)
    department = forms.ModelChoiceField(Department.objects.all(), required=False)
    squadron = forms.ModelChoiceField(Squadron.objects.all(), required=False)
    grade = forms.IntegerField(required=False, min_value=1, max_value=200)
    photo_file = forms.ImageField(required=False)
    cover_photo = forms.ImageField(required=False)
    year_level = forms.IntegerField(required=False, min_value=1, max_value=4)

    def __init__(self, data, files, *, user, is_student):
        super().__init__(data, files)
        self.user = user
        self.is_student = is_student

    def clean_stu_id(self):
        value = self.cleaned_data['stu_id']
        if self.is_student and value and Student.objects.exclude(user=self.user).filter(stu_id=value).exists():
            raise forms.ValidationError('學號已存在，請使用其他值。')
        return value

    def save_student(self):
        student = getattr(self.user, 'student', None) or Student(user=self.user)
        student.stu_id = self.cleaned_data['stu_id'] or student.stu_id or f'S{self.user.pk:04d}'
        for key in ('grade', 'department', 'squadron', 'year_level'):
            if key in self.data and (key != 'grade' or self.cleaned_data[key]):
                setattr(student, key, self.cleaned_data[key])
        student.save()

    def clean(self):
        data = super().clean()
        for key in ('photo_file', 'cover_photo'):
            image = data.get(key)
            if not image:
                continue
            if settings.RENDER_EPHEMERAL_MEDIA:
                raise forms.ValidationError('未啟用永久儲存，請聯絡管理員設定 R2。')
            if image.image.format not in ('JPEG', 'PNG', 'GIF', 'WEBP'):
                raise forms.ValidationError('請使用 JPEG、PNG、GIF 或 WebP 圖片。')
        return data
