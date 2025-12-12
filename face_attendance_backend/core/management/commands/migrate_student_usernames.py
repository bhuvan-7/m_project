"""
Management command to migrate existing students' usernames from USN to email.
This updates all existing students so they can login with email as username.

Usage:
    python manage.py migrate_student_usernames
"""

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from core.models import Student
from django.db import transaction

User = get_user_model()


class Command(BaseCommand):
    help = 'Migrate existing students usernames from USN to email'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without actually changing it',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
        
        # Get all students
        students = Student.objects.select_related('user').all()
        
        updated_count = 0
        skipped_count = 0
        error_count = 0
        
        self.stdout.write(f'\nFound {students.count()} students to process...\n')
        
        for student in students:
            user = student.user
            
            # Skip if user is not a student
            if user.role != 'student':
                self.stdout.write(
                    self.style.WARNING(f'Skipping {user.username} - not a student')
                )
                skipped_count += 1
                continue
            
            # Get email from Student model or User model
            email = student.email or user.email
            
            if not email:
                self.stdout.write(
                    self.style.ERROR(f'❌ Skipping {user.username} (USN: {student.usn}) - No email found')
                )
                error_count += 1
                continue
            
            email_lower = email.lower()
            
            # Check if username is already the email
            if user.username.lower() == email_lower:
                self.stdout.write(
                    self.style.SUCCESS(f'✓ {user.username} already uses email as username')
                )
                skipped_count += 1
                continue
            
            # Check if email username already exists
            if User.objects.filter(username__iexact=email_lower).exclude(pk=user.pk).exists():
                self.stdout.write(
                    self.style.ERROR(
                        f'❌ Cannot update {user.username} (USN: {student.usn}) - '
                        f'Email {email} already exists as username for another user'
                    )
                )
                error_count += 1
                continue
            
            # Update username
            if not dry_run:
                try:
                    with transaction.atomic():
                        old_username = user.username
                        user.username = email_lower
                        user.email = email  # Ensure email is set
                        user.save()
                        
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'✓ Updated {old_username} → {email_lower} (USN: {student.usn})'
                            )
                        )
                        updated_count += 1
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'❌ Error updating {user.username}: {str(e)}')
                    )
                    error_count += 1
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f'Would update {user.username} → {email_lower} (USN: {student.usn})'
                    )
                )
                updated_count += 1
        
        # Summary
        self.stdout.write('\n' + '='*60)
        self.stdout.write(self.style.SUCCESS(f'\nMigration Summary:'))
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')
        self.stdout.write(f'  Errors:  {error_count}')
        self.stdout.write(f'  Total:   {students.count()}')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('\nThis was a DRY RUN - No changes were made'))
            self.stdout.write('Run without --dry-run to apply changes')
        else:
            self.stdout.write(self.style.SUCCESS('\n✅ Migration completed!'))
            self.stdout.write('\nStudents can now login with:')
            self.stdout.write('  Username: Their email address')
            self.stdout.write('  Password: Their USN')

