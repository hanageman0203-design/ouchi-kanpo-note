from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Memo


class MemberCreationForm(UserCreationForm):
    email = forms.EmailField(
        label="メールアドレス",
        required=True,
    )

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "このメールアドレスはすでに登録されています。"
            )

        return email


class MemoForm(forms.ModelForm):
    """メモの入力フォーム。製品と会員はビューが設定する。"""

    class Meta:
        model = Memo
        fields = ("note", "effectiveness", "taken_date")
        labels = {
            "note": "メモ",
            "effectiveness": "効き目",
            "taken_date": "飲んだ日",
        }
        widgets = {
            "note": forms.Textarea(attrs={"rows": 4}),
            "taken_date": forms.DateInput(attrs={"type": "date"}),
        }
