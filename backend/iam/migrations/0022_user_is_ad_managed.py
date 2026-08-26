from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("iam", "0021_fix_auditee_iam_groups")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="is_ad_managed",
            field=models.BooleanField(
                default=False,
                editable=False,
                help_text=(
                    "The account was automatically provisioned from Active Directory "
                    "and must not use a local password."
                ),
            ),
        )
    ]
