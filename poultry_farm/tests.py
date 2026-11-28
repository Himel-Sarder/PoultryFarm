from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from accounts.models import User
from farms.models import FarmProfile
from products.models import Product, Coupon
from orders.models import Cart, CartItem, Order
from social.models import FarmPost


class PoultryMarketplaceFunctionalTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(
            email='seller@example.com',
            password='Password123!',
            full_name='Rahim Farmer',
            user_type='seller',
            phone_number='01700000001',
        )
        self.buyer = User.objects.create_user(
            email='buyer@example.com',
            password='Password123!',
            full_name='Karim Buyer',
            user_type='buyer',
            phone_number='01700000002',
        )
        self.farm = FarmProfile.objects.create(
            seller=self.seller,
            farm_name='Green Valley Poultry',
            location='Gazipur',
            description='Fresh organic poultry farm',
            is_verified=True,
        )
        self.product = Product.objects.create(
            seller=self.seller,
            name='Desi Murgi (1.2kg)',
            category='desi_murgi',
            description='Free-range desi chicken',
            price=Decimal('550.00'),
            unit='kg',
            quantity=5,
            is_available=True,
            is_featured=True,
        )
        self.out_of_stock = Product.objects.create(
            seller=self.seller,
            name='Sold Out Eggs',
            category='egg',
            description='Farm eggs',
            price=Decimal('150.00'),
            unit='dozen',
            quantity=0,
            is_available=True,
        )
        self.coupon = Coupon.objects.create(
            code='SAVE10',
            discount_percent=10,
            min_order_amount=Decimal('200.00'),
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=7),
            max_uses=10,
            is_active=True,
        )
        self.post = FarmPost.objects.create(
            seller=self.seller,
            content='Fresh batch of Desi Murgi ready today!',
        )

    def test_home_and_public_pages(self):
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Green Valley Poultry')
        self.assertContains(resp, 'Desi Murgi (1.2kg)')
        self.assertContains(resp, 'css/style.css')
        self.assertContains(resp, 'js/main.js')

        resp_products = self.client.get(reverse('products:product_list'), {
            'in_stock': '1',
            'sort': 'rating',
            'min_price': '500',
            'max_price': '600',
            'farm': self.farm.pk,
        })
        self.assertEqual(resp_products.status_code, 200)
        self.assertContains(resp_products, 'Desi Murgi (1.2kg)')
        self.assertNotContains(resp_products, 'Sold Out Eggs')

        resp_farms = self.client.get(reverse('farms:farm_list'))
        self.assertEqual(resp_farms.status_code, 200)
        self.assertContains(resp_farms, 'Green Valley Poultry')

    def test_cart_checkout_and_cancel_flow(self):
        self.client.login(email='buyer@example.com', password='Password123!')

        # Out-of-stock product cannot be added
        resp_oos = self.client.get(reverse('orders:add_to_cart', args=[self.out_of_stock.pk]))
        self.assertRedirects(resp_oos, reverse('products:product_detail', args=[self.out_of_stock.pk]))

        # Add in-stock product
        resp_add = self.client.get(reverse('orders:add_to_cart', args=[self.product.pk]))
        self.assertRedirects(resp_add, reverse('orders:cart'))
        cart = Cart.objects.get(buyer=self.buyer)
        self.assertEqual(cart.items.count(), 1)

        # Validate coupon
        resp_coupon = self.client.post(reverse('products:validate_coupon'), {
            'code': 'SAVE10',
            'amount': '550.00',
        })
        self.assertEqual(resp_coupon.status_code, 200)
        self.assertTrue(resp_coupon.json()['valid'])
        self.assertEqual(resp_coupon.json()['discount'], 55.0)

        # Checkout
        resp_checkout = self.client.post(reverse('orders:checkout'), {
            'delivery_address': 'House 12, Dhanmondi, Dhaka',
            'phone_number': '01700000002',
            'payment_method': 'bkash',
            'transaction_id': 'TRX987654',
            'coupon_code': 'SAVE10',
        })
        self.assertRedirects(resp_checkout, reverse('orders:order_list'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 4)

        order = Order.objects.get(buyer=self.buyer)
        self.assertEqual(order.total_amount, Decimal('495.00'))

        # Download order invoice PDF
        resp_pdf = self.client.get(reverse('orders:order_pdf', args=[order.pk]))
        self.assertEqual(resp_pdf.status_code, 200)
        self.assertEqual(resp_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(resp_pdf.content.startswith(b'%PDF-'))

        # Cancel order restores stock
        resp_cancel = self.client.post(reverse('orders:cancel_order', args=[order.pk]))
        self.assertRedirects(resp_cancel, reverse('orders:order_list'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 5)

    def test_social_and_chat_endpoints(self):
        self.client.login(email='buyer@example.com', password='Password123!')

        # Feed search & farm filter
        resp_feed = self.client.get(reverse('social:feed'), {'q': 'Desi Murgi', 'farm': self.farm.pk})
        self.assertEqual(resp_feed.status_code, 200)
        self.assertContains(resp_feed, 'Green Valley Poultry')
        self.assertContains(resp_feed, 'Fresh batch of Desi Murgi ready today!')

        # Like post
        resp_like = self.client.post(reverse('social:like_post', args=[self.post.pk]))
        self.assertEqual(resp_like.status_code, 200)
        self.assertTrue(resp_like.json()['liked'])
        self.assertEqual(resp_like.json()['count'], 1)

        # Comment post
        resp_comment = self.client.post(reverse('social:add_comment', args=[self.post.pk]), {
            'comment': 'Looks very fresh!'
        })
        self.assertEqual(resp_comment.status_code, 200)
        self.assertTrue(resp_comment.json()['success'])
        self.assertEqual(resp_comment.json()['count'], 1)

        # Chat PRG redirect
        resp_chat = self.client.post(reverse('chat:chat_detail', args=[self.seller.pk]), {
            'message': 'Is Desi Murgi available tomorrow?'
        })
        self.assertRedirects(resp_chat, reverse('chat:chat_detail', args=[self.seller.pk]))

        # Buyer profile page
        resp_profile = self.client.get(reverse('accounts:profile'))
        self.assertEqual(resp_profile.status_code, 200)
        self.assertContains(resp_profile, 'Karim Buyer')

        # AI chat JSON
        resp_ai = self.client.post(reverse('chat:ai_chat'), {
            'message': 'What products are available?'
        })
        self.assertEqual(resp_ai.status_code, 200)
        self.assertIn('Desi Murgi', resp_ai.json()['response'])
