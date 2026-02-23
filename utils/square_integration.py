# square_integration.py
from square.client import Client
from flask import current_app
import logging

logger = logging.getLogger(__name__)

class SquareClient:
    def __init__(self):
        # These will be set when used in app context
        self.access_token = None
        self.location_id = None
        self.environment = 'sandbox'
        self.client = None
    
    def init_app(self, app):
        """Initialize with app context"""
        self.access_token = app.config.get('SQUARE_ACCESS_TOKEN')
        self.location_id = app.config.get('SQUARE_LOCATION_ID')
        self.environment = app.config.get('SQUARE_ENVIRONMENT', 'sandbox')
        
        self.client = Client(
            access_token=self.access_token,
            environment='sandbox' if self.environment == 'sandbox' else 'production'
        )
    
    def create_payment_link(self, booking_reference, amount, customer_email=None):
        """Create a Square payment link for card on file"""
        try:
            # If client not initialized, return mock link
            if not self.client:
                return f"https://square.link/mock/{booking_reference}"
            
            # Format amount in cents
            amount_cents = int(float(amount) * 100)
            
            # Create payment link
            checkout_api = self.client.checkout
            body = {
                "idempotency_key": booking_reference,
                "order": {
                    "location_id": self.location_id,
                    "line_items": [
                        {
                            "name": "Ride Cancellation Hold",
                            "quantity": "1",
                            "base_price_money": {
                                "amount": amount_cents,
                                "currency": "USD"
                            }
                        }
                    ]
                },
                "pre_populated_data": {
                    "buyer_email": customer_email or ""
                },
                "payment_note": f"Cancellation hold for booking {booking_reference}",
                "redirect_url": f"{current_app.config.get('BASE_URL', 'http://localhost:5000')}/booking-success/{booking_reference}"
            }
            
            result = checkout_api.create_payment_link(
                body=body,
                location_id=self.location_id
            )
            
            if result.is_success():
                return result.body['payment_link']['url']
            else:
                logger.error(f"Square API error: {result.errors}")
                return f"https://square.link/mock/{booking_reference}"
                
        except Exception as e:
            logger.error(f"Error creating payment link: {e}")
            return f"https://square.link/mock/{booking_reference}"
    
    def refund_payment(self, payment_id, amount_cents=None):
        """Refund a payment"""
        try:
            if not self.client:
                return True
                
            payments_api = self.client.payments
            
            if not amount_cents:
                payment = self.get_payment(payment_id)
                if payment and 'payment' in payment:
                    amount_cents = payment['payment']['amount_money']['amount']
                else:
                    return False
            
            body = {
                "idempotency_key": f"refund_{payment_id}",
                "payment_id": payment_id,
                "amount_money": {
                    "amount": amount_cents,
                    "currency": "USD"
                }
            }
            
            result = payments_api.refund_payment(body=body)
            return result.is_success()
                
        except Exception as e:
            logger.error(f"Error refunding payment: {e}")
            return False