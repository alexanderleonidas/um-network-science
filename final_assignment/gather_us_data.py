import os
import time
import praw
import prawcore
import pandas as pd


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

input_dir = "input"
output_dir = "output-us"

no_requests = 0
prev_time = time.time()

# For every .csv file in the input directory
for f in os.listdir(input_dir):
    print(f"INFO: processing file with name '{f}'")

    # Ensure this file has not yet been processed
    if f in os.listdir(output_dir):
        print(f"INFO: already processed file with name '{f}'")
        continue

    # Load the data in this file into a DataFrame
    df = pd.read_csv(f"{input_dir}/{f}").drop(columns=["Unnamed: 0"])
    if df.columns.size == 12:
        df = df.drop(columns=["0"], index=[0])
    df.columns = ["text", "id", "subreddit", "metareddit", "time", "author", "no_upvotes", "no_downvotes", "author_link_karma", "author_karma", "author_is_gold"]

    # Gather output-us data
    user_subreddit_data = []
    for identifier in df["id"].unique():
        # Ensure we are not violating the rate limit of the API (100 requests per minute)
        if no_requests >= 100:
            time.sleep((prev_time + 61) - time.time())

            no_requests = 0
            prev_time = time.time()

        # Ensure 'identifier' corresponds with a submission
        no_requests += 2
        submission = reddit.submission(identifier)
        try:
            author = submission.author
        except prawcore.NotFound:
            print(f"INFO: ID {identifier} belongs to a comment")
            continue

        # Ensure the author's account has not been deleted ...
        if author is None:
            print(f"INFO: author of submission with ID {identifier} is deleted")
            continue

        # ... or suspended
        no_requests += 1
        try:
            author_id = author.id
        except (AttributeError, prawcore.NotFound):
            print(f"INFO: author of submission with ID {identifier} is suspended")
            continue

        # Log the output-us data
        user_subreddit_data.append([
            identifier,
            author_id,
            submission.subreddit.id,
            submission.created_utc,
            submission.score,
            submission.upvote_ratio
        ])
        no_requests += 5

    df_user_subreddit = pd.DataFrame(user_subreddit_data, columns=["submission_id", "author_id", "subreddit_id", "time", "no_upvotes", "upvote_ratio"])
    df_user_subreddit["time"] = pd.to_datetime(df_user_subreddit["time"], unit="s")
    df_user_subreddit.to_csv(f"{output_dir}/{f}", index=False)
