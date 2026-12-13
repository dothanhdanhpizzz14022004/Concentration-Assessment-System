import { useState } from "react";

interface VideoPlayerProps {
  videoUrl: string | null;
}

export default function VideoPlayer({ videoUrl }: VideoPlayerProps) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  if (!videoUrl) {
    return <div className="video-empty">Buổi này chưa có video tracking.</div>;
  }
  if (failedUrl === videoUrl) {
    return (
      <div className="video-empty">
        Trình duyệt không thể phát video này. Hãy kiểm tra codec MP4.
      </div>
    );
  }

  return (
    <video
      key={videoUrl}
      controls
      autoPlay
      muted
      playsInline
      onError={() => setFailedUrl(videoUrl)}
    >
      <source src={videoUrl} type="video/mp4" />
      Trình duyệt không hỗ trợ video.
    </video>
  );
}
