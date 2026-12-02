// OCR bawaan macOS (framework Vision) lewat JavaScript for Automation.
// Pakai: osascript -l JavaScript ocr_mac.js gambar1.png gambar2.png ...
// Keluaran: JSON, satu isian per gambar: daftar baris teks, kotak baris, dan kotak tiap kata
// (koordinat Vision 0..1, titik asal kiri bawah).
ObjC.import('Vision');
ObjC.import('Foundation');

function bacaSatu(path, bahasa) {
  var url = $.NSURL.fileURLWithPath(path);
  var h = $.VNImageRequestHandler.alloc.initWithURLOptions(url, $({}));
  var req = $.VNRecognizeTextRequest.alloc.init;
  req.recognitionLevel = 0;            // akurat
  req.usesLanguageCorrection = false;  // jangan "membetulkan" ejaan
  if (bahasa) req.recognitionLanguages = $(bahasa);
  var err = Ref();
  if (!h.performRequestsError($([req]), err)) return null;
  var baris = [];
  var res = req.results;
  for (var i = 0; i < res.count; i++) {
    var obs = res.objectAtIndex(i);
    var c = obs.topCandidates(1).objectAtIndex(0);
    var s = c.string.js;
    var b = obs.boundingBox;
    var o = {teks: s, yakin: c.confidence, kotak: [b.origin.x, b.origin.y, b.size.width, b.size.height], kata: []};
    var re = /\S+/g, m;
    while ((m = re.exec(s)) !== null) {
      var e2 = Ref();
      var ob = c.boundingBoxForRangeError($.NSMakeRange(m.index, m[0].length), e2);
      var k = ob ? ob.boundingBox : null;
      o.kata.push({t: m[0], awal: m.index, kotak: k ? [k.origin.x, k.origin.y, k.size.width, k.size.height] : null});
    }
    baris.push(o);
  }
  return baris;
}

function run(argv) {
  var hasil = [];
  for (var i = 0; i < argv.length; i++) {
    var b = bacaSatu(argv[i], ['id-ID', 'en-US']);
    if (b === null) b = bacaSatu(argv[i], null);
    hasil.push({berkas: argv[i], baris: b});
  }
  return JSON.stringify(hasil);
}
