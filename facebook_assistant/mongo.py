from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

MONGO = os.getenv("MONGO")
client = MongoClient(MONGO)
db = client['FacebookAssistant']
comments_collection = db['comments']
message_collection = db['messages']
faq_collection = db['FAQ']