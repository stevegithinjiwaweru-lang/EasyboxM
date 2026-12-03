from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0002_order_completed_at_order_delivery_notes_and_more"),
        ("vendors", "0005_branchdispatcherassignment_and_assignment_audit"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="branch",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="orders",
                to="vendors.vendorbranch",
            ),
        ),
    ]
