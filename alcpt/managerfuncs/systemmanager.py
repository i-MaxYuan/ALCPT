from math import ceil

from django.db.models import Q
from django.utils import timezone
from datetime import datetime
from django.contrib.auth.hashers import make_password

from alcpt.models import User, Department, Squadron, Student
from alcpt.definitions import UserType
from alcpt.managerfuncs import system
from alcpt.exceptions import IllegalArgumentError
from alcpt.utility import save_file


# A Q objects(django.db.models.Q) is an object used to encapsulate a collection of keyword arguments.
def query_users(*, department: Department, grade: int, squadron: Squadron, name: str):
    queries = Q()
    query_content = ""

    if department:
        queries &= Q(student__department=department)
        query_content += "department="+str(department)

    if grade:
        queries &= Q(student__grade=grade)
        query_content += "&grade="+str(grade)

    if squadron:
        queries &= Q(student__squadron=squadron)
        query_content += "&squadron="+str(squadron)

    if name:
        queries &= Q(reg_id__icontains=name) | Q(name__icontains=name)
        query_content += "&name="+str(name)

    users = User.objects.filter(queries).order_by('-privilege')

    return query_content, users


# systemmanager create many users
# A Q objects(django.db.models.Q) is an object used to encapsulate a collection of keyword arguments.
# def create_users(reg_ids: list, privilege: int):
# def create_users(reg_ids: list, privilege: int, identity: int):
#     queries = Q()
#
#     for reg_id in reg_ids:
#         queries |= Q(reg_id=reg_id)
#
#     existed_users = User.objects.filter(queries)
#
#     if existed_users:
#         raise IllegalArgumentError("Existed user: {}".format(', '.join([user.reg_id for user in existed_users])))
#
#     # bulk_create an object manager method which takes as input an array of objects created using the class constructor
#     User.objects.bulk_create([User(reg_id=reg_id,
#                                    identity=2,
#                                    privilege=privilege,
#                                    password=make_password(reg_id)) for reg_id in reg_ids])
#
#     return User.objects.filter(queries)


def update_user(user: User, name: str, gender: int, introduction: str, photo):
    from django.db import transaction

    fields = ['name', 'gender', 'introduction', 'update_time']
    if photo:
        previous = user.photo
        system.user_photo_storage(user, photo)
        fields.append('photo')
    if user.cover_photo and not user.cover_photo._committed:
        fields.append('cover_photo')
    user.name = name
    user.gender = gender
    user.introduction = introduction
    user.save(update_fields=fields)
    if photo and previous and previous.name not in (user.photo.name, previous.field.get_default()):
        def cleanup():
            if not User.objects.filter(photo=previous.name).exists():
                previous.storage.delete(previous.name)
        transaction.on_commit(cleanup, robust=True)
    return user
