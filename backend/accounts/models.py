from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models

from core.constants import Roles
from core.models import TimeStampedModel


class UserManager(BaseUserManager):
    def create_user(self, email, phone, full_name, password=None, role=Roles.FARMER, **extra_fields):
        if not email:
            raise ValueError('Email is required.')
        if not phone:
            raise ValueError('Phone number is required.')
        email = self.normalize_email(email).lower()
        user = self.model(
            email=email,
            phone=phone.strip(),
            full_name=full_name.strip(),
            role=role,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, phone, full_name, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        return self.create_user(
            email=email,
            phone=phone,
            full_name=full_name,
            password=password,
            role=Roles.ADMIN,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=16, choices=Roles.CHOICES, default=Roles.FARMER, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name', 'phone']

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.full_name} ({self.role})'


class FarmerProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='farmer_profile')
    address = models.TextField(blank=True, default='')
    village = models.CharField(max_length=120, db_index=True)
    district = models.CharField(max_length=120, db_index=True)
    state = models.CharField(max_length=120, default='Punjab')

    class Meta:
        ordering = ['user__full_name']

    def __str__(self):
        return f'{self.user.full_name} - {self.village}, {self.district}'


class StaffProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_profile')
    assigned_centres = models.ManyToManyField(
        'procurement.ProcurementCentre',
        related_name='assigned_staff',
        blank=True,
    )

    def __str__(self):
        return f'Staff: {self.user.full_name}'
