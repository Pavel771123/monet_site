from django import forms
from django.contrib.auth.models import User

class GenerateArticleForm(forms.Form):
    topic = forms.CharField(
        label='Тема статьи', 
        max_length=200, 
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'О чем написать статью?'})
    )

class UserRegisterForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    password_confirm = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'label': 'Подтверждение пароля'}))

    class Meta:
        model = User
        fields = ['username', 'email']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_password_confirm(self):
        password = self.cleaned_data.get('password')
        password_confirm = self.cleaned_data.get('password_confirm')
        if password and password_confirm and password != password_confirm:
            raise forms.ValidationError('Пароли не совпадают')
        return password_confirm
