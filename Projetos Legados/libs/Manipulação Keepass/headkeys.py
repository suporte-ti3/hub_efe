from pykeepass import PyKeePass
from difflib import SequenceMatcher
from datetime import datetime

def compare_kp(client, entry):
    similarity = SequenceMatcher(None, client, entry).ratio()
    if similarity > 0.99:
        return True
    else:
        return False

def read_kp(keepass_file, password):
    try:
        kp = PyKeePass(keepass_file, password=password)
        entries = kp.entries
        response = str(kp)
        return response, entries
    except Exception as e:
        print(e)
        return None, None

def read_entrys_kp(client, entries):
    for entry in entries:
        title = entry.title
        similarity = compare_kp(client, title)
        if similarity == True:
            return entry
    return False