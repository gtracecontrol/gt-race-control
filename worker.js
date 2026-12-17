const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: JSON_HEADERS,
  });
}

function parseDuration(value) {
  const match = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(value || "");
  if (!match) return null;
  return Number(match[1] || 0) * 3600
    + Number(match[2] || 0) * 60
    + Number(match[3] || 0);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== "/api/youtube-search") {
      return env.ASSETS.fetch(request);
    }

    if (request.method !== "GET") {
      return json({ error: "Use GET to search YouTube." }, 405);
    }

    const query = (url.searchParams.get("q") || "").trim().slice(0, 100);
    const searchType = url.searchParams.get("type") === "channel" ? "channel" : "video";
    if (query.length < 2) {
      return json({ error: "Enter at least two characters to search." }, 400);
    }
    if (!env.YOUTUBE_API_KEY) {
      return json({
        error: "YouTube search is not configured yet. Add the YOUTUBE_API_KEY secret to the brycky Cloudflare Worker.",
      }, 503);
    }

    const searchParams = new URLSearchParams({
      part: "snippet",
      type: searchType,
      ...(searchType === "video" ? { videoEmbeddable: "true", videoSyndicated: "true" } : {}),
      maxResults: searchType === "video" ? "50" : "50",
      safeSearch: "moderate",
      regionCode: "US",
      q: query,
      key: env.YOUTUBE_API_KEY,
    });

    try {
      const searchResponse = await fetch(
        "https://www.googleapis.com/youtube/v3/search?" + searchParams,
      );
      const searchData = await searchResponse.json();
      if (!searchResponse.ok) {
        const reason = searchData?.error?.errors?.[0]?.reason;
        if (reason === "quotaExceeded" || reason === "dailyLimitExceeded") {
          return json({ error: "YouTube search has reached its daily API quota. Try again tomorrow." }, 429);
        }
        return json({ error: "YouTube search could not complete. Check the API key and YouTube Data API v3 settings." }, 502);
      }

      if (searchType === "channel") {
        const channels = (searchData.items || []).map((item) => {
          const snippet = item.snippet || {};
          const thumbnails = snippet.thumbnails || {};
          return {
            id: item.id?.channelId,
            title: snippet.title || "Untitled channel",
            description: snippet.description || "",
            thumbnail: thumbnails.high?.url || thumbnails.medium?.url || thumbnails.default?.url || "",
          };
        }).filter((channel) => channel.id);
        return new Response(JSON.stringify({ channels }), {
          headers: { ...JSON_HEADERS, "cache-control": "public, max-age=60" },
        });
      }

      const ids = (searchData.items || [])
        .map((item) => item.id?.videoId)
        .filter(Boolean);
      if (!ids.length) return json({ videos: [] });

      const detailsParams = new URLSearchParams({
        part: "contentDetails,statistics",
        id: ids.join(","),
        key: env.YOUTUBE_API_KEY,
      });
      const detailsResponse = await fetch(
        "https://www.googleapis.com/youtube/v3/videos?" + detailsParams,
      );
      const detailsData = detailsResponse.ok ? await detailsResponse.json() : { items: [] };
      const detailsById = new Map((detailsData.items || []).map((item) => [item.id, item]));

      const videos = (searchData.items || []).map((item) => {
        const id = item.id?.videoId;
        const snippet = item.snippet || {};
        const details = detailsById.get(id) || {};
        const thumbnails = snippet.thumbnails || {};
        return {
          id,
          title: snippet.title || "Untitled video",
          channelTitle: snippet.channelTitle || "",
          channelId: snippet.channelId || null,
          publishedAt: snippet.publishedAt || null,
          thumbnail: thumbnails.medium?.url || thumbnails.high?.url || thumbnails.default?.url || "",
          duration: parseDuration(details.contentDetails?.duration),
          viewCount: details.statistics?.viewCount != null
            ? Number(details.statistics.viewCount)
            : null,
        };
      }).filter((video) => video.id);

      return new Response(JSON.stringify({ videos }), {
        headers: {
          ...JSON_HEADERS,
          "cache-control": "public, max-age=60",
        },
      });
    } catch (error) {
      return json({ error: "Unable to reach YouTube right now. Please try again." }, 502);
    }
  },
};
