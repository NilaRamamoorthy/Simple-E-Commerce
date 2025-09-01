from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from .models import Product, CartItem
from .forms import ProductForm, SearchForm

from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.shortcuts import render, redirect


def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # auto login after signup
            messages.success(request, "Registration successful. Welcome!")
            return redirect('shop:product-list')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})


# Product listing with optional search
class ProductListView(ListView):
    model = Product
    template_name = 'shop/product_list.html'
    context_object_name = 'products'
    paginate_by = 12

    def get_queryset(self):
        qs = super().get_queryset().order_by('-created_at')
        q = self.request.GET.get('q','').strip()
        if q:
            qs = qs.filter(name__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['search_form'] = SearchForm(self.request.GET or None)
        return ctx

class ProductDetailView(DetailView):
    model = Product
    template_name = 'shop/product_detail.html'
    context_object_name = 'product'

# Admin-only mixin
class StaffRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff

    def handle_no_permission(self):
        messages.error(self.request, "Admin access required.")
        return redirect('shop:product-list')

# CRUD for admin (Create/Update/Delete)
class ProductCreateView(StaffRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = 'shop/product_form.html'
    success_url = reverse_lazy('shop:product-list')

    def form_valid(self, form):
        messages.success(self.request, "Product created.")
        return super().form_valid(form)

class ProductUpdateView(StaffRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = 'shop/product_form.html'
    success_url = reverse_lazy('shop:product-list')

    def form_valid(self, form):
        messages.success(self.request, "Product updated.")
        return super().form_valid(form)

class ProductDeleteView(StaffRequiredMixin, DeleteView):
    model = Product
    template_name = 'shop/product_confirm_delete.html'
    success_url = reverse_lazy('shop:product-list')

    def delete(self, request, *args, **kwargs):
        messages.success(self.request, "Product deleted.")
        return super().delete(request, *args, **kwargs)


# Add to cart (POST)
@login_required
@require_POST
def add_to_cart(request, pk):
    product = get_object_or_404(Product, pk=pk)
    qty = int(request.POST.get('quantity', 1))
    if product.stock < 1:
        messages.error(request, "Sorry, this product is out of stock.")
        return redirect(product.get_absolute_url())

    # limit quantity to stock
    qty = max(1, min(qty, product.stock))

    cart_item, created = CartItem.objects.get_or_create(user=request.user, product=product)
    if not created:
        # increment but don't exceed stock
        new_qty = min(cart_item.quantity + qty, product.stock)
        cart_item.quantity = new_qty
    else:
        cart_item.quantity = qty
    cart_item.save()
    messages.success(request, f"Added {cart_item.product.name} x {cart_item.quantity} to cart.")
    return redirect('shop:cart')

@login_required
@require_POST
def remove_from_cart(request, pk):
    # pk is CartItem id
    cart_item = get_object_or_404(CartItem, pk=pk, user=request.user)
    cart_item.delete()
    messages.success(request, "Item removed from cart.")
    return redirect('shop:cart')

@login_required
def cart_view(request):
    items = CartItem.objects.filter(user=request.user).select_related('product')
    total = sum(item.line_total() for item in items)
    return render(request, 'shop/cart.html', {'items': items, 'total': total})

# Optional: simple checkout (reduce stock and clear cart)
@login_required
def checkout(request):
    items = CartItem.objects.filter(user=request.user).select_related('product')
    # basic check: ensure stock suffices
    for item in items:
        if item.product.stock < item.quantity:
            messages.error(request, f"Not enough stock for {item.product.name}.")
            return redirect('shop:cart')

    # reduce stock
    for item in items:
        p = item.product
        p.stock -= item.quantity
        p.save()
    # clear cart
    items.delete()
    messages.success(request, "Checkout successful — thank you for your purchase!")
    return redirect('shop:product-list')
