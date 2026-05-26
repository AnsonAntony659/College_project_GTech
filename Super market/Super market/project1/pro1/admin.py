from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import (
    CartItem,
    Category,
    CustomerProfile,
    DeliveryLocation,
    DeliveryTimeSlot,
    Fruits,
    Invoice,
    Order,
    OrderItem,
    PasswordResetOTP,
    Payment,
    ProductReview,
    Products,
    WishlistItem,
)


class CustomerProfileInline(admin.StackedInline):
    model = CustomerProfile
    can_delete = False
    extra = 0


class UserAdmin(BaseUserAdmin):
    inlines = [CustomerProfileInline]


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(Products)
class ProductsAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'price', 'quantity')
    search_fields = ('name',)


@admin.register(Fruits)
class FruitsAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'price', 'stock', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('title', 'description')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'Fruits', 'Vegetables', 'Dairy', 'created_at')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'total_amount', 'created_at')
    list_filter = ('status', 'created_at')
    inlines = [OrderItemInline]
    actions = ['mark_processing', 'mark_packed', 'mark_out_for_delivery', 'mark_delivered']

    @admin.action(description='Mark as Processing')
    def mark_processing(self, request, queryset):
        queryset.update(status=Order.STATUS_PROCESSING)

    @admin.action(description='Mark as Packed')
    def mark_packed(self, request, queryset):
        queryset.update(status=Order.STATUS_PACKED)

    @admin.action(description='Mark as Out for Delivery')
    def mark_out_for_delivery(self, request, queryset):
        queryset.update(status=Order.STATUS_OUT_FOR_DELIVERY)

    @admin.action(description='Mark as Delivered')
    def mark_delivered(self, request, queryset):
        queryset.update(status=Order.STATUS_DELIVERED)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('order', 'amount', 'status', 'transaction_id', 'paid_at')
    list_filter = ('status',)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'order', 'email_sent', 'created_at')


@admin.register(DeliveryTimeSlot)
class DeliveryTimeSlotAdmin(admin.ModelAdmin):
    list_display = ('date', 'start_time', 'end_time', 'max_orders', 'is_active')
    list_filter = ('date', 'is_active')


@admin.register(DeliveryLocation)
class DeliveryLocationAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'city', 'pincode', 'is_default')


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'fruit', 'added_at')


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'fruit', 'quantity', 'added_at')


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('fruit', 'user', 'rating', 'created_at')
    list_filter = ('rating',)


@admin.register(PasswordResetOTP)
class PasswordResetOTPAdmin(admin.ModelAdmin):
    list_display = ('email', 'otp_code', 'created_at', 'is_used')
