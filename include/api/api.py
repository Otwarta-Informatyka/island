import base64
import io
import json
import logging
import os
import shutil
import socket
import zipfile
import psutil

import requests
from Crypto.Cipher import AES

import include.api.config.config as apiconfig

logger = logging.getLogger("esit.island")


def encrypt(data, key):
    try:
        result = []
        encoded_key = bytes.fromhex(key)
        if not (len(encoded_key) == 16):
            raise Exception(
                f"Incorrect network key. Current length: {len(encoded_key)}"
            )
        cipher = AES.new((encoded_key), AES.MODE_GCM)
        ciphertext, tag = cipher.encrypt_and_digest(data.encode("utf-8"))
        result.append(ciphertext)
        result.append(cipher.nonce)
        result.append(tag)
        return result
    except Exception as exception:
        logging.exception(f"lib.py: encrypt(): {exception}")
        return False


def decrypt(data, key):
    try:
        encoded_key = bytes.fromhex(key)
        if not (len(encoded_key) == 16):
            raise Exception(
                f"Incorrect network key. Current length: {len(encoded_key)}"
            )
        cipher = AES.new((encoded_key), AES.MODE_GCM, data[1])
        result = cipher.decrypt_and_verify(data[0], data[2]).decode("utf-8")
        return result
    except Exception as exception:
        logging.exception(f"lib.py: decrypt(): {exception}")
        return False

        
def ping(device_name, listener_url, heartbeat, misc=None):
    try:

        data = {
            'device_type': 'ctf_island',
            'device_name': socket.gethostname() + f" - {device_name}",
            'ip_addr': socket.gethostbyname(socket.gethostname()),
            'cpu_total' : int(os.cpu_count()),
            'cpu_free': ((100-psutil.cpu_percent(interval=1))/100)*float(os.cpu_count()),
            'mem_total': psutil.virtual_memory().total / (1024 ** 2),
            'mem_free': psutil.virtual_memory().free / (1024 ** 2),
            'heartbeat': heartbeat,
            'misc': json.dumps(misc or {})
        }

        data_to_decrypt = json.loads('{"content":"", "nonce":""}')
        headers = {"Content-Type": "application/json; charset=utf-8"}

        encrypted = encrypt(json.dumps(data), apiconfig.network_private_key)
        if not encrypted:
            raise Exception("Encryption failed")
        data_to_decrypt["content"] = base64.b64encode(encrypted[0]).decode("utf-8")
        data_to_decrypt["nonce"] = base64.b64encode(encrypted[1]).decode("utf-8")
        data_to_decrypt["tag"] = base64.b64encode(encrypted[2]).decode("utf-8")
        
        api_connection = requests.post(
            listener_url + "/app/process.php?r=ping",
            json=data_to_decrypt,
            headers=headers,
            timeout=(5, 30),
        )

        try:
            api_connection.raise_for_status()
        except Exception:
            logger.error("Cannot establish connection with web application instance!")
            return False
        else:
            return True

    except Exception as exception:
        logger.exception(f"lib.py: ping(): An exception occurred.")
        return False


def ask_for_inout(data):
    try:
        data["worker_name"] = socket.gethostname()
        data["worker_addr"] = socket.gethostbyname(socket.gethostname())

        logger.info(
            f'Asked {data["listenerUrl"]} for inout of problem {data["problem_id"]}...'
        )
        encrypted = encrypt(json.dumps(data), apiconfig.network_private_key)
        data_to_send = json.loads('{"content":"", "nonce":""}')
        data_to_send["content"] = base64.b64encode(encrypted[0]).decode("utf-8")
        data_to_send["nonce"] = base64.b64encode(encrypted[1]).decode("utf-8")
        data_to_send["tag"] = base64.b64encode(encrypted[2]).decode("utf-8")

        headers = {"Content-Type": "application/json; charset=utf-8"}

        if data["listenerUrl"]!=apiconfig.web_url:
            logger.warning("Submission's 'listenerUrl' is not equal to 'web_url' variable declared in config.")

        api_connection = requests.post(
            apiconfig.web_url + "/app/process.php?r=ask_for_inout",
            json=data_to_send,
            headers=headers,
            timeout=(5, 30),
        )

        if api_connection.status_code == 403:
            logger.info(
                "Request is forbidden. Consider adding worker to the whitelist in web application GUI."
            )
            return False

        try:
            api_connection.raise_for_status()
        except Exception:
            logger.error("An error occured when asking for inout!")
            return False

        return decode_and_extract_zip(
            api_connection.content,
            str(os.path.dirname(os.path.realpath(__file__)))
            + "/../inout/"
            + str(data["problem_id"]),
        )

    except Exception as exception:
        logger.exception(f"lib.py: ask_for_inout(): {exception}")
        return False

def decode_and_extract_zip(
    b64string,
    output_dir,
    max_files=10000,
    max_uncompressed_size=512 * 1024 * 1024,
    max_zip_size=128 * 1024 * 1024,
):
    try:
        zip_bytes = base64.b64decode(b64string, validate=True)
        zip_stream = io.BytesIO(zip_bytes)
        target_dir = os.path.abspath(output_dir)

        if len(zip_bytes) > max_zip_size:
            return False

        with zipfile.ZipFile(zip_stream, "r") as zip_ref:
            members = zip_ref.infolist()
            if len(members) > max_files:
                return False

            total_size = 0

            for member in members:
                size = member.file_size
                if size < 0:
                    return False
                if size > max_uncompressed_size - total_size:
                    return False
                total_size += size

                target_path = os.path.abspath(os.path.join(target_dir, member.filename))
                if os.path.commonpath([target_dir, target_path]) != target_dir:
                    raise Exception(f"ZipSlip: {member.filename}")

            for member in members:
                zip_ref.extract(member, target_dir)
    except zipfile.BadZipFile as exception:
        logger.exception(
            "lib.py: decode_and_extract_zip(): "
            "Invalid ZIP archive (size: %d bytes)",
            len(zip_bytes)
        )
        return False
    except Exception as exception:
        logger.exception(f"lib.py: decode_and_extract_zip(): {exception}")
        return False
    else:
        return True