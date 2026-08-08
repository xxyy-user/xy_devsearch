from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Profile


@receiver(post_save, sender=User)
def createProfile(sender, instance, created, **kwargs):
    if created:
        user = instance
        Profile.objects.create(
            user=user,
            username=user.username,
            email=user.email,
            name=user.first_name,
        )


@receiver(post_save, sender=Profile)          # ← 新增:监听 Profile 的保存
def updateUser(sender, instance, created, **kwargs):
    profile = instance                        # 本次被保存的 profile 对象
    user = profile.user                       # 一对一反向:从 profile 走到 user

    if created == False:                      # 守卫:只在"更新"时执行,创建时跳过
        user.first_name = profile.name or ''
        user.username = profile.username
        user.email = profile.email or ''      # None → '' 
        user.save()                          # 落库(注意:这行会再次触发 post_save(User))


@receiver(post_delete, sender=Profile)
def deleteUser(sender, instance, **kwargs):
    user = instance.user
    user.delete()

# post_save.connect(profileUpdated, sender=Profile)
# post_delete.connect(deleteUser, sender=Profile)