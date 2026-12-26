#!/usr/bin/env python
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "Online_Exam.settings")
    try:
        from django.core.management import execute_from_command_line
    except ModuleNotFoundError as error:
        if error.name != "django":
            raise
        raise ImportError(
            "Couldn't import Django. Install the requirements and activate the virtual environment."
        ) from error
    execute_from_command_line(sys.argv)
