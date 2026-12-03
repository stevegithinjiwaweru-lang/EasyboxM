from django.core.files.storage import storages


def delivery_proof_storage():
    return storages["delivery_proofs"]
