import os
import time
import praw
import prawcore
import pandas as pd


def exhaust_comment_tree(comments, parent_comment_id, uu_data, req_vars):
    for c in comments:
        if isinstance(c, praw.reddit.models.MoreComments):
            req_vars[0] += 1
            exhaust_comment_tree(c.comments(), parent_comment_id, uu_data, req_vars)
            continue

        # Ensure we are not violating the rate limit of the API (100 requests per minute)
        no_requests, prev_time = req_vars
        if no_requests >= 100:
            time.sleep((prev_time + 61) - time.time())

            req_vars[0] = 0
            req_vars[1] = time.time()

        comment_id = c.id

        # Determine the author's ID
        # If author is deleted or suspended -> ID is unknown
        author = c.author
        author_id = "unknown"

        if author is None:
            print(f"INFO: author of comment with ID {comment_id} is deleted")
        else:
            try:
                author_id = author.id
            except (AttributeError, prawcore.NotFound):
                print(f"INFO: author of comment with ID {comment_id} is suspended")

        # Log the output data
        uu_data.append([
            comment_id,
            parent_comment_id,
            author_id,
            c.created_utc,
            c.score
        ])
        req_vars[0] += 6

        exhaust_comment_tree(c.replies, comment_id, uu_data, req_vars)


# Establish connection with the Reddit API
with open("Reddit API credentials.txt") as f:
    client_id, client_secret, user_agent = f.readlines()

    client_id = client_id.replace("\n", "")
    client_secret = client_secret.replace("\n", "")

reddit = praw.Reddit(
    client_id=client_id,
    client_secret=client_secret,
    user_agent=user_agent
)

input_dir = "output-us"
output_dir = "output-uu"

request_variables = [0, time.time()]

# For every .csv file in the input directory
for f in os.listdir(input_dir)[:1]:
    print(f"INFO: processing file with name '{f}'")

    # Ensure this file has not yet been processed
    if f in os.listdir(output_dir):
        print(f"INFO: already processed file with name '{f}'")
        continue

    # Load the data in this file into a DataFrame
    df = pd.read_csv(f"{input_dir}/{f}")

    # Gather output data
    user_user_data = []
    for identifier in df["submission_id"]:
        no_comments = df[df["submission_id"] == identifier]["no_comments"].iloc[0]
        if no_comments < 1 or no_comments > 1000:
            continue

        request_variables[0] += 2
        submission = reddit.submission(identifier)
        exhaust_comment_tree(submission.comments, identifier, user_user_data, request_variables)

    df_user_user = pd.DataFrame(user_user_data, columns=["comment_id", "parent_comment_id", "author_id", "time", "no_upvotes"])
    df_user_user["time"] = pd.to_datetime(df_user_user["time"], unit="s")
    df_user_user.to_csv(f"{output_dir}/{f}", index=False)
