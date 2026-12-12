// Accept only JSON on stdin. Never load, execute or log project files.
import Foundation
import NaturalLanguage

struct Request: Decodable {
    let query: [String]
    let terms: [String]
}

let data = FileHandle.standardInput.readDataToEndOfFile()
guard let request = try? JSONDecoder().decode(Request.self, from:data),
      let model = NLEmbedding.wordEmbedding(for: .english) else {exit(1)}
var output = [[String: Double]]()
for word in request.query {
    var hits = [String: Double]()
    if model.contains(word) {
        for term in request.terms where term != word {
            let d = model.distance(between:word, and:term)
            if d > 0 && d <= 1.16 {hits[term]=d}
        }
    }
    output.append(hits)
}
FileHandle.standardOutput.write(try JSONEncoder().encode(output))
