from django.core.management.base import BaseCommand, CommandError
import os
import shutil
import numpy as np
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Remove all data for a student (faces folder + embeddings entries) and retrain classifier."

    def add_arguments(self, parser):
        parser.add_argument('usn', type=str, help='USN of the student to remove (case-sensitive)')
        parser.add_argument('--yes', '-y', action='store_true', help='Skip confirmation')

    def handle(self, *args, **options):
        usn = options['usn']
        confirm = options['yes']

        student_dir = os.path.join(settings.MEDIA_ROOT, 'student_faces', usn)
        emb_dir = os.path.join(settings.MEDIA_ROOT, 'embeddings')
        emb_path = os.path.join(emb_dir, 'embeddings.npz')
        clf_path = os.path.join(emb_dir, 'classifier.pkl')
        enc_path = os.path.join(emb_dir, 'label_encoder.pkl')

        if not confirm:
            ans = input(f"Are you sure you want to remove all data for '{usn}'? [y/N]: ")
            if ans.lower() != 'y':
                self.stdout.write(self.style.WARNING('Aborted by user.'))
                return

        # Remove student folder
        if os.path.exists(student_dir):
            try:
                shutil.rmtree(student_dir)
                self.stdout.write(self.style.SUCCESS(f"Removed folder: {student_dir}"))
            except Exception as e:
                raise CommandError(f"Failed to remove student folder: {e}")
        else:
            self.stdout.write(self.style.NOTICE(f"Student folder not found: {student_dir} (skipping)"))

        # Update embeddings.npz if present
        if os.path.exists(emb_path):
            data = np.load(emb_path, allow_pickle=True)
            X, y = data['X'], data['y']
            mask = (y != usn)
            X_new = X[mask]
            y_new = y[mask]

            removed = int(np.sum(~mask))
            self.stdout.write(f"Embeddings entries removed: {removed}")

            if X_new.shape[0] == 0:
                # No data left — remove embeddings and classifier files
                try:
                    os.remove(emb_path)
                except Exception:
                    pass
                try:
                    if os.path.exists(clf_path):
                        os.remove(clf_path)
                    if os.path.exists(enc_path):
                        os.remove(enc_path)
                except Exception:
                    pass
                self.stdout.write(self.style.WARNING('No embeddings left after removal. Removed classifier and encoder files.'))
            else:
                # Save filtered embeddings and retrain classifier
                np.savez_compressed(emb_path, X=X_new, y=y_new)
                self.stdout.write(self.style.SUCCESS(f"Saved updated embeddings: {emb_path} (samples={X_new.shape[0]})"))

                # Retrain classifier
                try:
                    from core.train_classifier import train_classifier
                    train_classifier(use_knn=False)
                    self.stdout.write(self.style.SUCCESS('Classifier retrained after removal.'))
                except Exception as e:
                    raise CommandError(f"Failed to retrain classifier: {e}")
        else:
            self.stdout.write(self.style.NOTICE('No embeddings file found — nothing to update.'))

        self.stdout.write(self.style.SUCCESS(f"Finished removing data for '{usn}'"))
