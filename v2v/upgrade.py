"""Pinned, opt-in Whisper Small. Existing Tiny remains the rollback."""
import json
from .assets import PINS,provision
from .whisper import Whisper

REV="536b0662742c02347bc0e980a01041f333bce120"
def small(online=False):
    files=dict(PINS["asr"]["files"])
    files.update({"model.bin":[483546902,"3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"],
                  "config.json":[2370,"e5047537059bd8f182d9ca64c470201585015187"]})
    PINS["small"]=dict(model="Systran/faster-whisper-small",revision=REV,files=files)
    try:
        return provision("small",online)
    finally:
        PINS.pop("small",None)

class Small(Whisper):
    def __init__(self):
        folder=small()
        super().__init__()
        self.model.unload_model()
        self.model=self.ct.models.Whisper(str(folder),device="cpu",compute_type="float32",
                                          inter_threads=1,intra_threads=4)
        config=json.loads((folder/"config.json").read_bytes())
        if self.codes!={self.vocab[i][2:-2] for i in config["lang_ids"]}:
            raise ValueError("language mapping differs")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["check","fetch"])
    small(parser.parse_args().action=="fetch")
    print("verified",REV)
