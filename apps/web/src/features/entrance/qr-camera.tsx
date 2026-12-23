"use client";

import { useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { t } from "@/lib/i18n";
import { Button } from "@/components/ui/button";
import styles from "./entrance.module.css";

const FRAME_MS = 150; // Several reads a second keeps a scan well inside ATT-1's 1 second.

/** The back camera, read for QR codes. jsQR works in every browser, unlike the
 * BarcodeDetector API, which desktop Chrome on Windows lacks. */
export function QrCamera({ onCode }: { onCode: (text: string) => void }) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [isOn, setIsOn] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const onCodeRef = useRef(onCode);
  useEffect(() => {
    onCodeRef.current = onCode;
  }, [onCode]);

  useEffect(() => {
    if (!isOn) return;
    let stream: MediaStream | null = null;
    let timer: number | undefined;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", { willReadFrequently: true });
    const read = () => {
      const video = videoRef.current;
      if (video && context && video.readyState >= 2 && video.videoWidth > 0) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        context.drawImage(video, 0, 0);
        const frame = context.getImageData(0, 0, canvas.width, canvas.height);
        const found = jsQR(frame.data, frame.width, frame.height, {
          inversionAttempts: "dontInvert",
        });
        if (found?.data) onCodeRef.current(found.data);
      }
      timer = window.setTimeout(read, FRAME_MS);
    };
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: "environment" }, audio: false })
      .then((media) => {
        stream = media;
        if (videoRef.current) {
          videoRef.current.srcObject = media;
          void videoRef.current.play();
        }
        read();
      })
      .catch(() => {
        setProblem(t("entrance.camera_problem"));
        setIsOn(false);
      });
    return () => {
      window.clearTimeout(timer);
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [isOn]);

  return (
    <div className={styles.camera}>
      {isOn ? (
        <video
          ref={videoRef}
          className={styles.video}
          muted
          playsInline
          aria-label={t("entrance.camera")}
        />
      ) : (
        <Button
          variant="primary"
          onClick={() => {
            setProblem(null);
            setIsOn(true);
          }}
        >
          {t("entrance.start_camera")}
        </Button>
      )}
      {problem && <p className={styles.problem}>{problem}</p>}
    </div>
  );
}
