"use strict";
importScripts("closetnet.js");

async function modelFile(suffix) {
  const res = await fetch("../model/closet_effnet_b0." + suffix);
  if (!res.ok) throw new Error("모델 다운로드 실패");
  return res;
}

async function loadNet() {
  const [spec, weights] = await Promise.all([
    modelFile("json").then(r => r.json()),
    modelFile("f16.b64.txt").then(r => r.text()),
  ]);
  const bin = atob(weights.trim()), bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bytes.length; i++) bytes[i] = bin.charCodeAt(i);
  return ClosetNet.load(spec, bytes.buffer);
}

let net;
self.onmessage = async ({data: pixels}) => {
  try {
    net ||= loadNet();
    const model = await net;
    const input = ClosetNet.preprocess(pixels, model.spec);
    const scores = ClosetNet.softmax(ClosetNet.forward(model, input));
    self.postMessage(scores.map((p, i) => [model.spec.classes[i], p])
      .sort((a, b) => b[1] - a[1]).slice(0, 3));
  } catch {
    net = null;
    self.postMessage(null);
  }
};
