from src.modules.realtime_conversation import InterviewBot
from src.modules.post_conversation import PostConversationProcessor
from src.utils.env import load_api_keys

def main():
    load_api_keys()

    """Main function to run the interview and post conversation processing"""
    try:
        bot = InterviewBot()
        timestamp, pass_rate = bot.main()
    except Exception as e:
        print(f"An error occurred during the interview: {e}")
        result = None
    else:
        postcon = PostConversationProcessor(timestamp, pass_rate)
        result = postcon.run()
    result = None 
    if result is not None:
        print(result)

    input("Press enter to exit")

def eval_candidate(timestamp, pass_rate):
    postcon = PostConversationProcessor(str(timestamp), pass_rate)
    result = postcon.run()
    print(result)

# Run the main.py file
if __name__ == '__main__':
    """Run the main function"""
    #main()
    #eval_candidate(1725184560, 47)