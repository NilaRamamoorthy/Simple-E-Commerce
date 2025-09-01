from django import forms
from .models import Product

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'price', 'image', 'stock', 'description']

# Manual search form (simple)
class SearchForm(forms.Form):
    q = forms.CharField(required=False, label='', widget=forms.TextInput(attrs={'placeholder': 'Search products...'}))
