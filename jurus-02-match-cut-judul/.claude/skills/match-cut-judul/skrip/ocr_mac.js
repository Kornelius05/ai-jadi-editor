// OCR bawaan macOS (framework Vision) lewat JavaScript for Automation.
// Pakai: osascript -l JavaScript ocr_mac.js "<pola regex kata>" gambar1.png gambar2.png ...
// Keluaran: JSON, satu isian per gambar: baris teks + kotak (koordinat Vision 0..1, titik asal kiri bawah)
// + kotak tiap kemunculan kata yang dicari.
ObjC.import('Vision');
ObjC.import('Foundation');

function bacaSatu(path, pola, bahasa) {
  var url = $.NSURL.fileURLWithPath(path);
  var h = $.VNImageRequestHandler.alloc.initWithURLOptions(url, $({}));
  var req = $.VNRecognizeTextRequest.alloc.init;
  req.recognitionLevel = 0;            // akurat
  req.usesLanguageCorrection = false;  // jangan "membetulkan" ejaan judul
  if (bahasa) req.recognitionLanguages = $(bahasa);
  var err = Ref();
  if (!h.performRequestsError($([req]), err)) return null;
  var re = new RegExp('(^|[^\\p{L}\\p{N}])(' + pola + ')(?![\\p{L}\\p{N}])', 'giu');
  var baris = [];
  var res = req.results;
  for (var i = 0; i < res.count; i++) {
    var obs = res.objectAtIndex(i);
    var c = obs.topCandidates(1).objectAtIndex(0);
    var s = c.string.js;
    var b = obs.boundingBox;
    var o = {teks: s, kotak: [b.origin.x, b.origin.y, b.size.width, b.size.height], temu: []};
    re.lastIndex = 0;
    var m;
    while ((m = re.exec(s)) !== null) {
      var mulai = m.index + m[1].length;
      var e2 = Ref();
      var ob = c.boundingBoxForRangeError($.NSMakeRange(mulai, m[2].length), e2);
      if (ob) {
        var k = ob.boundingBox;
        o.temu.push({teks: m[2], awal: mulai, kotak: [k.origin.x, k.origin.y, k.size.width, k.size.height]});
      }
      if (re.lastIndex === m.index) re.lastIndex++;
    }
    baris.push(o);
  }
  return baris;
}

function run(argv) {
  var pola = argv[0];
  var hasil = [];
  for (var i = 1; i < argv.length; i++) {
    var b = bacaSatu(argv[i], pola, ['id-ID', 'en-US']);
    if (b === null) b = bacaSatu(argv[i], pola, null);
    hasil.push({berkas: argv[i], baris: b});
  }
  return JSON.stringify(hasil);
}
