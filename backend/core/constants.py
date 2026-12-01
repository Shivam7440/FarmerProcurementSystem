class Roles:
    FARMER = 'FARMER'
    STAFF = 'STAFF'
    ADMIN = 'ADMIN'

    CHOICES = [
        (FARMER, 'Farmer'),
        (STAFF, 'Staff'),
        (ADMIN, 'Admin'),
    ]


class BookingStatus:
    CONFIRMED = 'confirmed'
    WAITING = 'waiting'
    CALLED = 'called'
    SERVING = 'serving'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
    NO_SHOW = 'no_show'

    CHOICES = [
        (CONFIRMED, 'Confirmed'),
        (WAITING, 'Waiting'),
        (CALLED, 'Called'),
        (SERVING, 'Serving'),
        (COMPLETED, 'Completed'),
        (CANCELLED, 'Cancelled'),
        (NO_SHOW, 'No Show'),
    ]

    ACTIVE = [CONFIRMED, WAITING, CALLED, SERVING]
    IN_QUEUE = [WAITING]
    IN_SERVICE = [CALLED, SERVING]
    TERMINAL = [COMPLETED, CANCELLED, NO_SHOW]

    ALLOWED_TRANSITIONS = {
        CONFIRMED: {WAITING, CANCELLED},
        WAITING: {CALLED, CANCELLED},
        CALLED: {SERVING, NO_SHOW},
        SERVING: {COMPLETED},
        COMPLETED: set(),
        CANCELLED: set(),
        NO_SHOW: set(),
    }


class PaymentStatus:
    PENDING = 'pending'
    PARTIAL = 'partial'
    PAID = 'paid'

    CHOICES = [
        (PENDING, 'Pending'),
        (PARTIAL, 'Partial'),
        (PAID, 'Paid'),
    ]


class PaymentMethod:
    CASH = 'cash'
    BANK_TRANSFER = 'bank_transfer'
    UPI = 'upi'
    CHEQUE = 'cheque'

    CHOICES = [
        (CASH, 'Cash'),
        (BANK_TRANSFER, 'Bank Transfer'),
        (UPI, 'UPI'),
        (CHEQUE, 'Cheque'),
    ]


class CropType:
    WHEAT = 'Wheat'
    PADDY = 'Paddy'
    MUSTARD = 'Mustard'
    MAIZE = 'Maize'
    COTTON = 'Cotton'

    CHOICES = [
        (WHEAT, 'Wheat'),
        (PADDY, 'Paddy'),
        (MUSTARD, 'Mustard'),
        (MAIZE, 'Maize'),
        (COTTON, 'Cotton'),
    ]


class NotificationType:
    REGISTRATION = 'registration'
    BOOKING_CONFIRMED = 'booking_confirmed'
    BOOKING_CHECKED_IN = 'booking_checked_in'
    BOOKING_CANCELLED = 'booking_cancelled'
    BOOKING_NO_SHOW = 'booking_no_show'
    FARMER_CALLED = 'farmer_called'
    FARMER_SERVING = 'farmer_serving'
    PROCUREMENT_COMPLETED = 'procurement_completed'
    PAYMENT_RECORDED = 'payment_recorded'

    CHOICES = [
        (REGISTRATION, 'Registration'),
        (BOOKING_CONFIRMED, 'Booking Confirmed'),
        (BOOKING_CHECKED_IN, 'Checked In'),
        (BOOKING_CANCELLED, 'Booking Cancelled'),
        (BOOKING_NO_SHOW, 'No Show'),
        (FARMER_CALLED, 'Farmer Called'),
        (FARMER_SERVING, 'Serving Started'),
        (PROCUREMENT_COMPLETED, 'Procurement Completed'),
        (PAYMENT_RECORDED, 'Payment Recorded'),
    ]
