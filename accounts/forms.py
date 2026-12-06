from django.contrib.auth.forms import UserCreationForm, AuthenticationForm


class CustomUserCreationForm(UserCreationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if "username" in self.fields:
            self.fields["username"].label = "نام کاربری"
            self.fields["username"].help_text = "حداکثر ۱۵۰ کاراکتر؛ فقط حروف، اعداد و @/./+/-/_ مجاز است."

        if "password1" in self.fields:
            self.fields["password1"].label = "رمز عبور"
            self.fields["password1"].help_text = "حداقل ۸ کاراکتر و ترجیحاً ترکیبی از حروف و اعداد باشد."

        if "password2" in self.fields:
            self.fields["password2"].label = "تکرار رمز عبور"
            self.fields["password2"].help_text = ""


class CustomAuthenticationForm(AuthenticationForm):
    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)

        if "username" in self.fields:
            self.fields["username"].label = "نام کاربری"
            self.fields["username"].help_text = ""

        if "password" in self.fields:
            self.fields["password"].label = "رمز عبور"
            self.fields["password"].help_text = ""