// Runs on the audio thread: hands raw mic samples to the page.
// The AudioContext is created at 16 kHz, so the browser does the resampling.
class PcmTap extends AudioWorkletProcessor {
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) this.port.postMessage(ch.slice(0));
    return true;
  }
}
registerProcessor("pcm-tap", PcmTap);
