from django.test import SimpleTestCase

from ..models import Author, Comment, CommentLike, Entry, Follow, FollowRequest, Like


class Part2IndexMetadataTests(SimpleTestCase):
    def assertModelHasIndexes(self, model, expected_names):
        actual_names = {index.name for index in model._meta.indexes}
        for expected_name in expected_names:
            self.assertIn(expected_name, actual_names)

    def test_author_has_display_name_index(self):
        self.assertModelHasIndexes(Author, {"author_display_name_idx"})

    def test_entry_has_feed_and_profile_indexes(self):
        self.assertModelHasIndexes(
            Entry,
            {
                "entry_vis_pub_idx",
                "entry_author_pub_idx",
                "entry_author_vis_pub_idx",
            },
        )

    def test_interaction_tables_have_lookup_indexes(self):
        self.assertModelHasIndexes(Comment, {"comment_entry_pub_idx"})
        self.assertModelHasIndexes(Like, {"like_entry_pub_idx"})
        self.assertModelHasIndexes(CommentLike, {"commentlike_pub_idx"})

    def test_follow_tables_have_pending_and_list_indexes(self):
        self.assertModelHasIndexes(
            Follow,
            {"follow_follower_idx", "follow_following_idx"},
        )
        self.assertModelHasIndexes(FollowRequest, {"followreq_object_idx"})
