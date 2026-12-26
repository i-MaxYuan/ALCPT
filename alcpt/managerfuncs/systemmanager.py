from django.db.models import Q

from alcpt.models import User, Department, Squadron
from alcpt.managerfuncs import system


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
