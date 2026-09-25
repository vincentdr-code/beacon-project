import { ImageResponse } from "next/og";

export const size = { width: 192, height: 192 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        background: "#1C1C1A",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        borderRadius: 40,
      }}
    >
      <span
        style={{
          fontSize: 100,
          color: "#FAFAF8",
          fontFamily: "serif",
          fontWeight: 400,
          letterSpacing: -4,
        }}
      >
        B
      </span>
    </div>,
    { ...size }
  );
}
