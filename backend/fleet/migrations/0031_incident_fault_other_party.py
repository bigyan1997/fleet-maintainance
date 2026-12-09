from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('fleet', '0030_incident_time_driver'),
    ]

    operations = [
        migrations.AddField(
            model_name='incident',
            name='at_fault',
            field=models.CharField(blank=True, choices=[('Yes', 'Yes'), ('No', 'No'), ('Not sure', 'Not sure')], default='', max_length=10),
        ),
        migrations.AddField(
            model_name='incident',
            name='other_party_name',
            field=models.CharField(blank=True, default='', max_length=120),
        ),
        migrations.AddField(
            model_name='incident',
            name='other_party_rego',
            field=models.CharField(blank=True, default='', max_length=20),
        ),
        migrations.AddField(
            model_name='incident',
            name='other_party_phone',
            field=models.CharField(blank=True, default='', max_length=30),
        ),
    ]
