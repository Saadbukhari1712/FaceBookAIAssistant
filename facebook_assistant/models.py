from django.db import models
# class FacebookComment(models.Model):
#     comment_id = models.CharField(max_length=200, unique=True)  # Facebook comment ID
#     post_id = models.CharField(max_length=200)                  # The post the comment belongs to
#     user_name = models.CharField(max_length=200)                # Commenter's name
#     message = models.TextField()                                # Comment text
#     created_time = models.DateTimeField()                       # When comment was made
#
#     def __str__(self):
#         return f"{self.user_name}: {self.message}"
