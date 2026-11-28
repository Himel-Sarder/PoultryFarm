from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.db import transaction
from .models import Cart, CartItem, Order, OrderItem
from products.models import Product, Coupon
from notifications.models import Notification


@login_required
def cart_view(request):
    cart, _ = Cart.objects.get_or_create(buyer=request.user)
    return render(request, 'orders/cart.html', {'cart': cart})


@login_required
def add_to_cart_view(request, product_id):
    if not request.user.is_buyer:
        messages.error(request, 'Only buyers can add to cart.')
        return redirect('products:product_detail', pk=product_id)
    product = get_object_or_404(Product, pk=product_id, is_available=True)
    if product.quantity < 1:
        messages.warning(request, f'{product.name} is currently out of stock.')
        return redirect('products:product_detail', pk=product_id)
    try:
        qty = max(1, int(request.GET.get('qty') or request.POST.get('qty') or 1))
    except (ValueError, TypeError):
        qty = 1
    cart, _ = Cart.objects.get_or_create(buyer=request.user)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        new_qty = min(product.quantity, cart_item.quantity + qty)
        if new_qty > cart_item.quantity:
            cart_item.quantity = new_qty
            cart_item.save()
            messages.success(request, f'Updated quantity for {product.name} ({new_qty}).')
        else:
            messages.warning(request, 'Not enough stock available.')
    else:
        cart_item.quantity = min(product.quantity, qty)
        cart_item.save()
        messages.success(request, f'{product.name} added to cart.')
    return redirect('orders:cart')


@login_required
def update_cart_view(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id, cart__buyer=request.user)
    action = request.POST.get('action')
    if action == 'increase':
        if item.quantity < item.product.quantity:
            item.quantity += 1
            item.save()
    elif action == 'decrease':
        if item.quantity > 1:
            item.quantity -= 1
            item.save()
        else:
            item.delete()
    elif action == 'remove':
        item.delete()
    return redirect('orders:cart')


@login_required
def checkout_view(request):
    cart, _ = Cart.objects.get_or_create(buyer=request.user)
    if not cart.items.exists():
        messages.error(request, 'Your cart is empty.')
        return redirect('orders:cart')

    if request.method == 'POST':
        delivery_address = request.POST.get('delivery_address', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()
        payment_method = request.POST.get('payment_method', '')
        transaction_id = request.POST.get('transaction_id', '').strip()
        coupon_code = request.POST.get('coupon_code', '').strip().upper()

        if not all([delivery_address, phone_number, payment_method, transaction_id]):
            messages.error(request, 'All fields are required.')
            return render(request, 'orders/checkout.html', {'cart': cart})

        subtotal = cart.get_total()
        discount = 0
        valid_coupon = None

        if coupon_code:
            try:
                coupon = Coupon.objects.get(code=coupon_code)
                if coupon.is_valid() and subtotal >= coupon.min_order_amount:
                    discount = round(subtotal * coupon.discount_percent / 100, 2)
                    valid_coupon = coupon
                else:
                    messages.warning(request, 'Coupon is invalid or expired.')
            except Coupon.DoesNotExist:
                messages.warning(request, 'Invalid coupon code.')

        total = subtotal - discount

        # Group items by seller
        seller_items = {}
        for item in cart.items.all():
            seller = item.product.seller
            if seller not in seller_items:
                seller_items[seller] = []
            seller_items[seller].append(item)

        with transaction.atomic():
            # Validate stock for all items before creating orders
            for item in cart.items.select_related('product').all():
                if item.quantity > item.product.quantity:
                    messages.error(
                        request,
                        f'Not enough stock for {item.product.name} (available: {item.product.quantity}).'
                    )
                    return redirect('orders:cart')

            orders_created = []
            for seller, items in seller_items.items():
                seller_subtotal = sum(i.get_subtotal() for i in items)
                seller_discount = round(discount * seller_subtotal / subtotal, 2) if subtotal > 0 else 0
                seller_total = seller_subtotal - seller_discount

                order = Order.objects.create(
                    buyer=request.user,
                    seller=seller,
                    delivery_address=delivery_address,
                    phone_number=phone_number,
                    payment_method=payment_method,
                    transaction_id=transaction_id,
                    coupon_code=coupon_code,
                    discount_amount=seller_discount,
                    subtotal=seller_subtotal,
                    total_amount=seller_total,
                )
                for item in items:
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        product_name=item.product.name,
                        product_price=item.product.price,
                        quantity=item.quantity,
                        subtotal=item.get_subtotal(),
                    )
                    # Reduce product quantity
                    item.product.quantity -= item.quantity
                    item.product.save()
                orders_created.append(order)

                # Notify seller
                Notification.objects.create(
                    user=seller,
                    title='New Order Received',
                    message=f'You have a new order #{order.pk} from {request.user.full_name}.',
                    notification_type='order',
                    link=f'/orders/seller/{order.pk}/'
                )

            if valid_coupon:
                valid_coupon.used_count += 1
                valid_coupon.save()

            cart.items.all().delete()

        # Notify buyer
        Notification.objects.create(
            user=request.user,
            title='Order Placed Successfully',
            message=f'Your order has been placed. Total: ৳{total}',
            notification_type='order',
            link='/orders/my-orders/'
        )

        messages.success(request, f'Order placed successfully! Total: ৳{total}')
        return redirect('orders:order_list')

    return render(request, 'orders/checkout.html', {'cart': cart})


@login_required
def order_list_view(request):
    if request.user.is_buyer:
        orders = Order.objects.filter(buyer=request.user)
    else:
        orders = Order.objects.filter(seller=request.user)
    status_filter = request.GET.get('status', '')
    if status_filter:
        orders = orders.filter(status=status_filter)
    return render(request, 'orders/order_list.html', {'orders': orders, 'status_filter': status_filter})


@login_required
def order_detail_view(request, pk):
    if request.user.is_buyer:
        order = get_object_or_404(Order, pk=pk, buyer=request.user)
    else:
        order = get_object_or_404(Order, pk=pk, seller=request.user)
    return render(request, 'orders/order_detail.html', {'order': order})


@login_required
def seller_order_detail_view(request, pk):
    order = get_object_or_404(Order, pk=pk, seller=request.user)
    return render(request, 'orders/order_detail.html', {'order': order})


@login_required
def cancel_order_view(request, pk):
    order = get_object_or_404(Order, pk=pk, buyer=request.user)
    if order.can_cancel():
        order.status = 'cancelled'
        order.save()
        # Restore product quantity
        for item in order.items.all():
            if item.product:
                item.product.quantity += item.quantity
                item.product.save()
        Notification.objects.create(
            user=order.seller,
            title='Order Cancelled',
            message=f'Order #{order.pk} has been cancelled by buyer.',
            notification_type='order',
            link=f'/orders/seller/{order.pk}/'
        )
        messages.success(request, 'Order cancelled.')
    else:
        messages.error(request, 'This order cannot be cancelled.')
    return redirect('orders:order_list')


@login_required
def update_order_status_view(request, pk):
    if not request.user.is_seller:
        messages.error(request, 'Access denied.')
        return redirect('home')
    order = get_object_or_404(Order, pk=pk, seller=request.user)
    new_status = request.POST.get('status')
    valid_statuses = ['processing', 'delivered', 'cancelled']
    if new_status in valid_statuses:
        order.status = new_status
        order.save()
        status_messages = {
            'processing': 'Order marked as processing.',
            'delivered': 'Order marked as delivered.',
            'cancelled': 'Order cancelled.',
        }
        Notification.objects.create(
            user=order.buyer,
            title='Order Status Updated',
            message=f'Your order #{order.pk} is now {new_status}.',
            notification_type='order',
            link='/orders/my-orders/'
        )
        messages.success(request, status_messages.get(new_status, 'Status updated.'))
    return redirect('orders:order_detail', pk=pk)


@login_required
def order_pdf_view(request, pk):
    import io
    from django.db.models import Q
    from django.http import HttpResponse
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    order = get_object_or_404(
        Order.objects.select_related('buyer', 'seller', 'seller__farm_profile').prefetch_related('items'),
        Q(buyer=request.user) | Q(seller=request.user),
        pk=pk,
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Order_{order.pk}_Invoice",
    )

    brand_crimson = colors.HexColor("#9f1239")
    brand_dark = colors.HexColor("#6b0f26")
    brand_soft = colors.HexColor("#fff1f2")
    slate_dark = colors.HexColor("#0f172a")
    slate_muted = colors.HexColor("#64748b")
    border_col = colors.HexColor("#e2e8f0")

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle('InvTitle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=20, textColor=colors.white, leading=24)
    style_sub = ParagraphStyle('InvSub', parent=styles['Normal'], fontName='Helvetica', fontSize=9.5, textColor=colors.HexColor("#fde68a"), leading=13)
    style_head_right = ParagraphStyle('InvRight', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=11, textColor=colors.white, alignment=2, leading=15)
    style_head_right_sub = ParagraphStyle('InvRightSub', parent=styles['Normal'], fontName='Helvetica', fontSize=9, textColor=colors.HexColor("#ffe4e6"), alignment=2, leading=13)
    style_label = ParagraphStyle('Label', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.5, textColor=brand_crimson, leading=12)
    style_val = ParagraphStyle('Val', parent=styles['Normal'], fontName='Helvetica', fontSize=9.5, textColor=slate_dark, leading=13)
    style_val_bold = ParagraphStyle('ValBold', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9.5, textColor=slate_dark, leading=13)
    style_footer = ParagraphStyle('Footer', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5, textColor=slate_muted, alignment=1, leading=12)

    elements = []

    # Header Banner Table
    header_data = [[
        [
            Paragraph("PoultryFarm", style_title),
            Paragraph("100% Verified Local Farms &amp; Halal Certified", style_sub),
        ],
        [
            Paragraph(f"INVOICE #{order.pk}", style_head_right),
            Paragraph(f"Date: {order.created_at.strftime('%b %d, %Y %H:%M')}", style_head_right_sub),
            Paragraph(f"Status: {order.get_status_display()}", style_head_right_sub),
        ],
    ]]
    header_table = Table(header_data, colWidths=[105 * mm, 69 * mm])
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), brand_crimson),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 14),
        ('RIGHTPADDING', (0, 0), (-1, -1), 14),
        ('TOPPADDING', (0, 0), (-1, -1), 14),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 14),
        ('ROUNDEDCORNERS', [8, 8, 8, 8]),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 8 * mm))

    # Billing & Payment Info
    farm_name = order.seller.farm_profile.farm_name if order.seller.has_farm_profile else order.seller.full_name
    verified_text = "Verified" if order.payment_verified else "Pending Verification"
    info_data = [[
        [
            Paragraph("DELIVER TO", style_label),
            Paragraph(order.buyer.full_name, style_val_bold),
            Paragraph(f"Phone: {order.phone_number}", style_val),
            Paragraph(f"Address: {order.delivery_address}", style_val),
        ],
        [
            Paragraph("FARM &amp; PAYMENT DETAILS", style_label),
            Paragraph(f"Farm: {farm_name}", style_val_bold),
            Paragraph(f"Method: {order.get_payment_method_display()} ({verified_text})", style_val),
            Paragraph(f"TrxID: {order.transaction_id}", style_val),
        ],
    ]]
    info_table = Table(info_data, colWidths=[85 * mm, 85 * mm], hAlign='LEFT')
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), brand_soft),
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor("#fecdd3")),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 8 * mm))

    # Order Items Table
    item_rows = [[
        Paragraph("<b>#</b>", ParagraphStyle('TH', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, textColor=colors.white)),
        Paragraph("<b>Product</b>", ParagraphStyle('TH', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, textColor=colors.white)),
        Paragraph("<b>Unit Price</b>", ParagraphStyle('THR', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, textColor=colors.white, alignment=2)),
        Paragraph("<b>Qty</b>", ParagraphStyle('THC', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, textColor=colors.white, alignment=1)),
        Paragraph("<b>Subtotal</b>", ParagraphStyle('THR', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, textColor=colors.white, alignment=2)),
    ]]
    for idx, item in enumerate(order.items.all(), start=1):
        item_rows.append([
            Paragraph(str(idx), style_val),
            Paragraph(item.product_name, style_val_bold),
            Paragraph(f"BDT {item.product_price:.2f}", ParagraphStyle('R', parent=style_val, alignment=2)),
            Paragraph(str(item.quantity), ParagraphStyle('C', parent=style_val, alignment=1)),
            Paragraph(f"BDT {item.subtotal:.2f}", ParagraphStyle('RB', parent=style_val_bold, alignment=2)),
        ])

    items_table = Table(item_rows, colWidths=[12 * mm, 76 * mm, 32 * mm, 18 * mm, 36 * mm])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), brand_dark),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#fcf8f9")]),
        ('GRID', (0, 0), (-1, -1), 0.5, border_col),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 6 * mm))

    # Totals Summary Table
    totals_rows = [
        [Paragraph("Subtotal", style_val), Paragraph(f"BDT {order.subtotal:.2f}", ParagraphStyle('TR', parent=style_val, alignment=2))],
    ]
    if order.discount_amount:
        label = f"Discount ({order.coupon_code})" if order.coupon_code else "Discount"
        totals_rows.append([
            Paragraph(label, style_val),
            Paragraph(f"-BDT {order.discount_amount:.2f}", ParagraphStyle('TRD', parent=style_val, textColor=brand_crimson, alignment=2)),
        ])
    totals_rows.append([
        Paragraph("<b>Grand Total</b>", ParagraphStyle('GTL', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=11, textColor=brand_dark)),
        Paragraph(f"<b>BDT {order.total_amount:.2f}</b>", ParagraphStyle('GTR', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=11, textColor=brand_crimson, alignment=2)),
    ])

    totals_table = Table(totals_rows, colWidths=[45 * mm, 38 * mm], hAlign='RIGHT')
    totals_table.setStyle(TableStyle([
        ('BACKGROUND', (0, -1), (-1, -1), brand_soft),
        ('LINEABOVE', (0, -1), (-1, -1), 1, brand_crimson),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(totals_table)
    elements.append(Spacer(1, 14 * mm))

    # Footer
    elements.append(Paragraph("Thank you for ordering with PoultryFarm! For support, call +880 1745 532 992 or email hello@poultryfarm.bd.", style_footer))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="PoultryFarm_Order_{order.pk}.pdf"'
    return response
