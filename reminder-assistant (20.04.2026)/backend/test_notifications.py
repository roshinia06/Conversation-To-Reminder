import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import create_table, insert_task
from notifier import send_reminder
import time

def test_notifications():
    create_table()
    task_id = insert_task("Do laundry", "2026-04-19T10:00:00", 1.0)
    
    print("\n--- Testing Level 1 (Level 0 internally) ---")
    send_reminder(task_id, "Do laundry", 0)
    time.sleep(10)
    
    print("\n--- Testing Level 2 (Level 1 internally) ---")
    send_reminder(task_id, "Do laundry", 1)
    time.sleep(15)  # user has 15s to click before we test lvl 3
    
    print("\n--- Testing Level 3 (Level 2 internally) ---")
    send_reminder(task_id, "Do laundry", 2)
    time.sleep(10)
    
if __name__ == "__main__":
    test_notifications()
