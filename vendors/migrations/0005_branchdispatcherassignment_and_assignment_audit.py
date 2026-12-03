from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("vendors", "0004_vendoroperationalsettings_delivery_updates_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="vendorconfigurationauditlog",
            name="category",
            field=models.CharField(
                choices=[
                    ("PROFILE", "Profile"),
                    ("HOSTNAME", "Hostname"),
                    ("BRANCH", "Branch"),
                    ("DISPATCHER_ASSIGNMENT", "Dispatcher assignment"),
                    ("SCHEDULE", "Schedule"),
                    ("SERVICE_AREA", "Service area"),
                    ("ORDER_SETTINGS", "Order settings"),
                    ("INTEGRATION", "Integration"),
                    ("NOTIFICATIONS", "Notifications"),
                ],
                max_length=30,
            ),
        ),
        migrations.CreateModel(
            name="BranchDispatcherAssignment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("assigned_at", models.DateTimeField(auto_now_add=True)),
                ("is_active", models.BooleanField(default=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("assigned_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_branch_assignments", to=settings.AUTH_USER_MODEL)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="dispatcher_assignments", to="vendors.vendorbranch")),
                ("dispatcher", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="branch_assignments", to=settings.AUTH_USER_MODEL)),
                ("revoked_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="revoked_branch_assignments", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("dispatcher__last_name", "dispatcher__first_name")},
        ),
        migrations.AddConstraint(
            model_name="branchdispatcherassignment",
            constraint=models.UniqueConstraint(fields=("branch", "dispatcher"), name="unique_dispatcher_assignment_per_branch"),
        ),
        migrations.AddIndex(
            model_name="branchdispatcherassignment",
            index=models.Index(fields=["branch", "is_active"], name="branch_assignment_active_idx"),
        ),
        migrations.AddIndex(
            model_name="branchdispatcherassignment",
            index=models.Index(fields=["dispatcher", "is_active"], name="dispatcher_assign_active_idx"),
        ),
    ]
