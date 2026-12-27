// One serialized stdin request at a time. Only write to memory, never speak().
import AVFoundation

func send(_ object: Any) {
    let bytes = try! JSONSerialization.data(withJSONObject: object)
    FileHandle.standardOutput.write(bytes + Data([10]))
}

let voices = AVSpeechSynthesisVoice.speechVoices().filter {
    $0.voiceTraits.isEmpty && $0.identifier.hasPrefix("com.apple.voice.compact.")
}
send(voices.map { ["name": $0.name, "tag": $0.language, "id": $0.identifier] })

final class Writer: NSObject, AVSpeechSynthesizerDelegate, @unchecked Sendable {
    let synth = AVSpeechSynthesizer()
    var current: AVSpeechUtterance?
    var samples = Data()
    var rate = 0.0

    func next() {
        guard let line = readLine(),
              let request = try? JSONDecoder().decode([String:String].self, from: Data(line.utf8)),
              let text = request["text"],
              let voice = voices.first(where: { $0.identifier == request["id"] }),
              let selected = AVSpeechSynthesisVoice(identifier: voice.identifier),
              selected.identifier == voice.identifier, selected.language == voice.language,
              selected.voiceTraits.isEmpty else { exit(1) }
        let phrase = AVSpeechUtterance(string: text)
        phrase.voice = selected
        phrase.rate = AVSpeechUtteranceDefaultSpeechRate * 0.96
        current = phrase
        rate = 0
        samples = Data()
        synth.write(phrase) { buffer in
            guard let pcm = buffer as? AVAudioPCMBuffer else { exit(2) }
            let count = Int(pcm.frameLength)
            if count == 0 { return }
            guard pcm.format.channelCount == 1, let channel = pcm.floatChannelData else { exit(3) }
            let block = Data(bytes: channel[0], count: count * 4)
            let hz = pcm.format.sampleRate
            DispatchQueue.main.async {
                guard self.current === phrase else { exit(4) }
                if self.rate == 0 { self.rate = hz }
                guard hz == self.rate, Double(self.samples.count + block.count) <= hz * 180
                    else { exit(5) }
                self.samples.append(block)
            }
        }
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        DispatchQueue.main.async {
            guard self.current === utterance else { exit(6) }
            send(["rate": self.rate, "audio": self.samples.base64EncodedString()])
            self.current = nil
            self.samples = Data()
            DispatchQueue.main.async { self.next() }
        }
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        exit(7)
    }
}

let writer = Writer()
writer.synth.delegate = writer
DispatchQueue.main.async { writer.next() }
dispatchMain()
