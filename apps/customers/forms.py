from django import forms

from .models import Customer


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['name', 'phone']
        widgets = {
            'phone': forms.TextInput(attrs={'inputmode': 'tel'}),
        }

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        found = Customer.objects.filter(name__iexact=name)
        if self.instance.pk:
            found = found.exclude(pk=self.instance.pk)
        if found.exists():
            raise forms.ValidationError(
                f'A customer named "{name}" already exists. '
                'Use a different name, for example add a number or area.'
            )
        return name
