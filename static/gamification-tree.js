(function () {
  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function normalizeMode(mode) {
    return mode === "detail" ? "detail" : "card";
  }

  function renderPathGroup(paths, className) {
    return (paths || [])
      .map(function (pathData, index) {
        return "<path class=\"" + className + " segment-" + (index + 1) + "\" d=\"" + pathData + "\"></path>";
      })
      .join("");
  }

  function renderElement(element) {
    if (!element || !element.tag) {
      return "";
    }

    if (element.tag === "path") {
      return "<path class=\"" + element.className + "\" d=\"" + element.d + "\"></path>";
    }

    if (element.tag === "circle") {
      return "<circle class=\"" + element.className + "\" cx=\"" + element.cx + "\" cy=\"" + element.cy + "\" r=\"" + element.r + "\"></circle>";
    }

    if (element.tag === "ellipse") {
      return "<ellipse class=\"" + element.className + "\" cx=\"" + element.cx + "\" cy=\"" + element.cy + "\" rx=\"" + element.rx + "\" ry=\"" + element.ry + "\"></ellipse>";
    }

    return "";
  }

  function renderElements(elements) {
    return (elements || []).map(renderElement).join("");
  }

  var FAMILY_BY_TREE_TYPE = {
    blossom: "orchard",
    jacaranda: "orchard",
    maple: "fan",
    birch: "broadleaf",
    ginkgo: "fan",
    shsat: "fan",
    oak: "broadleaf",
    elm: "broadleaf",
    willow: "willow",
    redwood: "conifer",
    cedar: "conifer"
  };

  var SCENE_BY_FAMILY = {
    broadleaf: {
      roots: [
        "M174 244c-16 4-31 14-42 28",
        "M182 244c-2 11-3 21-1 30",
        "M193 244c16 4 31 14 43 28"
      ],
      trunk: "M165 244c-9-9-14-22-14-36V139c0-44 12-89 30-89 19 0 31 47 31 90v68c0 14-5 27-14 36H165Z",
      trunkShade: "M188 50c11 14 17 47 17 90v68c0 14-5 27-14 36h12c9-9 14-22 14-36V140c0-43-12-90-31-90h2Z",
      barkLines: [
        "M175 96c-2 28-2 73 0 116",
        "M188 90c2 32 2 84 0 126",
        "M181 126c0 18 0 44 0 70"
      ],
      branches: [
        "M179 145C164 132 150 116 133 96",
        "M190 137C210 123 226 106 240 87",
        "M176 169C159 159 144 147 124 132",
        "M192 162C213 154 230 144 248 129",
        "M183 121C185 103 191 87 202 73"
      ],
      twigs: [
        "M133 97c-8-6-16-9-26-10",
        "M241 88c7-7 15-11 25-14",
        "M124 132c-10-5-18-6-26-5",
        "M248 129c9-4 17-5 26-4"
      ],
      crownBack: [
        "M104 175c-7-34 9-68 39-84 18-9 37-11 53-7 13-23 39-39 66-39 18 0 35 6 47 17 24-2 49 10 61 32 18 0 33 11 40 28 11 28-3 61-31 77-12 6-24 9-35 8-16 23-46 34-78 31-24 14-54 16-79 7-17 7-39 7-55-1-18-10-30-29-28-50Z"
      ],
      crownMid: [
        "M118 181c-6-26 9-51 36-63 15-7 31-7 43-3 14-16 35-26 57-26 13 0 27 4 38 12 18-2 38 7 48 23 14 1 27 10 31 24 8 20-2 43-24 56-10 6-21 8-31 7-13 16-37 24-62 22-18 11-42 13-61 6-15 6-33 6-46 0-18-8-32-29-29-58Z"
      ],
      crownFront: [
        "M135 189c-4-19 8-38 30-47 12-5 25-5 36-2 12-11 28-18 45-18 11 0 21 3 30 8 15-2 31 5 40 18 11 1 20 8 24 20 6 17-3 36-21 47-8 5-17 7-25 6-10 12-29 18-49 16-16 8-35 8-51 1-11 5-26 5-36 0-16-8-28-27-23-49Z"
      ],
      highlights: [
        "M152 132c18-19 50-26 79-17-16 2-30 8-42 18-13-3-25-3-37-1Z"
      ],
      ornaments: [
        { tag: "ellipse", className: "living-tree-ornament fruit", cx: 165, cy: 198, rx: 4, ry: 6 },
        { tag: "ellipse", className: "living-tree-ornament fruit", cx: 202, cy: 184, rx: 4, ry: 6 },
        { tag: "ellipse", className: "living-tree-ornament fruit", cx: 228, cy: 166, rx: 4, ry: 6 }
      ]
    },
    orchard: {
      roots: [
        "M174 244c-16 5-30 15-40 28",
        "M182 244c-2 10-3 19-1 28",
        "M194 244c16 5 30 15 40 28"
      ],
      trunk: "M168 244c-8-8-12-20-12-33V144c0-43 11-90 27-90 17 0 28 46 28 89v68c0 13-4 25-12 33H168Z",
      trunkShade: "M188 54c10 15 15 47 15 89v68c0 13-4 25-12 33h11c8-8 12-20 12-33v-68c0-43-11-89-28-89h2Z",
      barkLines: [
        "M176 101c-2 28-2 73 0 111",
        "M188 95c2 32 2 81 0 121",
        "M182 132c0 17 0 40 0 64"
      ],
      branches: [
        "M181 145C166 129 152 111 136 90",
        "M189 143C206 128 221 111 236 92",
        "M176 166C161 158 145 148 128 135",
        "M193 164C210 157 225 148 244 135",
        "M183 123C188 106 195 91 205 77"
      ],
      twigs: [
        "M136 90c-7-6-15-9-23-11",
        "M237 92c7-7 14-11 22-13",
        "M128 135c-9-4-17-6-24-5",
        "M244 135c8-4 16-5 24-5"
      ],
      crownBack: [
        "M106 169c-5-22 7-44 28-53 18-8 39-3 51 11 12-10 28-16 45-16 10 0 19 2 28 7 14-13 33-20 52-18 23 1 42 14 50 33 15 2 27 13 30 28 5 24-10 48-36 58-9 4-19 4-28 3-12 13-29 21-49 23-16 1-31-2-43-9-12 8-28 12-43 10-23-2-45-16-50-37-10-2-19-8-27-19-5-8-7-14-8-21Z",
        "M123 128c-3-18 6-36 22-45 15-9 34-7 46 5 11 12 13 31 4 45-9 15-27 23-43 19-16-3-28-15-29-24Z"
      ],
      crownMid: [
        "M136 178c-4-19 7-37 26-46 16-7 34-5 46 5 9-7 20-11 32-11 8 0 16 2 23 5 11-8 25-12 39-11 18 1 33 11 39 25 11 2 19 10 22 22 4 18-7 36-27 43-7 3-15 3-21 2-9 9-23 15-38 16-13 1-25-2-35-7-10 6-22 8-34 7-19-2-36-12-41-29-18-1-28-8-31-21Z"
      ],
      crownFront: [
        "M150 187c-3-15 6-30 22-36 12-5 25-4 34 2 8-6 17-9 28-9 6 0 13 1 18 4 9-6 19-9 30-8 14 0 26 8 31 19 8 1 14 7 16 16 3 14-6 27-20 33-6 2-12 2-17 1-8 7-18 11-30 12-11 1-20-1-28-5-8 5-18 7-28 6-16-1-30-10-35-24-14-2-20-7-21-11Z"
      ],
      highlights: [
        "M157 133c14-15 42-21 66-15-13 3-25 8-34 16-11-2-22-2-32-1Z"
      ],
      ornaments: [
        { tag: "circle", className: "living-tree-ornament blossom", cx: 130, cy: 138, r: 6 },
        { tag: "circle", className: "living-tree-ornament blossom", cx: 157, cy: 116, r: 5 },
        { tag: "circle", className: "living-tree-ornament blossom", cx: 198, cy: 108, r: 6 },
        { tag: "circle", className: "living-tree-ornament blossom", cx: 230, cy: 130, r: 5 },
        { tag: "circle", className: "living-tree-ornament blossom", cx: 249, cy: 162, r: 5 },
        { tag: "circle", className: "living-tree-ornament blossom", cx: 177, cy: 185, r: 4 }
      ]
    },
    fan: {
      roots: [
        "M174 244c-16 5-31 15-42 29",
        "M182 244c-2 10-3 20-1 29",
        "M194 244c16 5 31 15 42 29"
      ],
      trunk: "M166 244c-8-8-13-20-13-34V146c0-42 12-86 29-86 18 0 30 45 30 87v63c0 14-5 26-13 34H166Z",
      trunkShade: "M188 60c10 14 16 46 16 87v63c0 14-5 26-13 34h11c8-8 13-20 13-34v-63c0-42-12-87-30-87h3Z",
      barkLines: [
        "M176 103c-2 27-2 73 0 111",
        "M188 97c2 31 2 81 0 121",
        "M182 132c0 17 0 41 0 66"
      ],
      branches: [
        "M180 145C162 130 146 112 129 91",
        "M189 141C208 126 224 109 240 90",
        "M177 167C160 157 144 148 125 134",
        "M193 163C212 156 228 148 247 134",
        "M183 125C186 108 192 93 203 79"
      ],
      twigs: [
        "M129 92c-8-7-15-10-23-12",
        "M240 90c8-7 15-10 24-12",
        "M125 134c-9-4-16-5-23-4",
        "M247 134c8-4 16-5 24-4"
      ],
      crownBack: [
        "M108 179c-5-24 8-49 33-61 15-7 30-9 43-6 11-18 31-30 54-30 14 0 27 4 38 10 17-8 39-8 57 1 18 10 30 28 31 48 17 8 28 25 26 43-3 24-24 42-49 44-10 15-27 25-47 29-18 4-36 2-50-5-14 7-32 10-50 8-26-4-51-19-59-44-17-7-25-17-27-37Z"
      ],
      crownMid: [
        "M125 183c-4-20 9-40 31-49 13-6 26-7 37-4 9-13 25-22 44-22 12 0 23 3 32 8 14-6 32-5 47 2 15 8 24 22 24 38 13 7 20 19 19 33-2 19-19 33-39 35-8 11-21 19-37 22-14 3-29 1-40-4-11 6-25 8-40 6-22-4-44-16-49-39-13-5-18-12-19-26Z"
      ],
      crownFront: [
        "M141 188c-3-15 8-30 25-36 10-4 20-5 28-3 7-9 20-15 34-15 10 0 18 2 26 6 11-4 24-3 35 2 11 6 18 16 18 28 10 5 15 14 14 25-2 14-14 25-29 27-6 8-16 14-28 16-11 2-22 1-30-3-9 5-20 6-31 4-17-3-34-11-39-29-11-4-15-9-15-22Z"
      ],
      highlights: [
        "M158 128c16-13 45-19 67-13-14 4-26 9-36 18-12-3-22-4-31-2Z"
      ],
      ornaments: [
        { tag: "ellipse", className: "living-tree-ornament fruit", cx: 144, cy: 151, rx: 7, ry: 4 },
        { tag: "ellipse", className: "living-tree-ornament fruit", cx: 205, cy: 115, rx: 8, ry: 4 },
        { tag: "ellipse", className: "living-tree-ornament fruit", cx: 244, cy: 152, rx: 7, ry: 4 }
      ]
    },
    willow: {
      roots: [
        "M174 244c-16 5-30 15-41 28",
        "M182 244c-2 10-3 20-1 29",
        "M194 244c16 5 30 15 41 28"
      ],
      trunk: "M168 244c-8-8-12-20-12-34V128c0-45 12-91 28-91 18 0 31 49 31 94v79c0 14-4 26-12 34H168Z",
      trunkShade: "M188 37c11 17 17 50 17 94v79c0 14-4 26-12 34h10c8-8 12-20 12-34v-79c0-45-13-94-31-94h4Z",
      barkLines: [
        "M177 86c-2 33-2 85 0 127",
        "M188 79c2 39 2 92 0 139",
        "M182 119c0 20 0 48 0 76"
      ],
      branches: [
        "M181 124C165 111 150 96 138 78",
        "M189 122C207 108 221 94 234 78",
        "M179 143C165 137 149 129 132 118",
        "M191 142C206 136 221 129 238 118"
      ],
      twigs: [
        "M138 79c-7-6-13-8-21-10",
        "M235 78c7-6 12-8 20-10",
        "M132 118c-8-3-14-4-20-4",
        "M238 118c7-3 13-4 20-4"
      ],
      crownBack: [
        "M132 137c-4-24 11-47 35-56 16-6 34-5 47 3 9-12 25-20 43-20 12 0 23 3 32 8 20 1 38 15 45 34 9 23 2 48-18 63-10 8-22 12-34 12-14 14-34 20-55 18-17 10-39 11-57 5-24-9-41-29-43-53-3-4-4-8-4-14Z"
      ],
      crownMid: [
        "M143 150c-4-17 8-34 28-40 13-4 28-3 38 4 8-8 19-13 32-13 8 0 16 2 23 5 15 1 28 10 33 24 7 17 1 36-14 47-7 5-16 8-25 8-11 10-26 15-42 14-13 7-29 8-43 4-18-7-31-22-34-40-2-4-2-8-1-13Z"
      ],
      crownFront: [
        "M150 164c-2-12 7-24 22-29 10-3 21-2 29 3 6-6 14-9 24-9 6 0 11 1 16 3 12 0 21 8 25 18 5 12 1 27-10 35-6 4-12 6-19 6-8 8-18 11-29 10-10 6-23 7-33 3-14-5-24-16-27-29-1-4-1-8 2-11Z"
      ],
      highlights: [
        "M162 107c12-10 35-15 53-10-11 3-19 7-27 14-10-2-18-3-26-4Z"
      ],
      ornaments: [
        { tag: "path", className: "living-tree-curtain", d: "M149 102c-4 29-5 58 0 89" },
        { tag: "path", className: "living-tree-curtain", d: "M163 97c-5 37-6 72 0 109" },
        { tag: "path", className: "living-tree-curtain", d: "M178 95c-4 42-5 81 0 123" },
        { tag: "path", className: "living-tree-curtain", d: "M193 96c-1 40 1 79 7 120" },
        { tag: "path", className: "living-tree-curtain", d: "M208 101c2 34 7 69 15 105" },
        { tag: "path", className: "living-tree-curtain", d: "M221 109c5 28 12 57 20 87" }
      ]
    },
    conifer: {
      roots: [
        "M174 244c-16 4-29 14-39 27",
        "M182 244c-2 10-3 19-1 28",
        "M194 244c16 4 29 14 39 27"
      ],
      trunk: "M170 244c-7-8-10-18-10-30V150c0-40 8-84 20-84 13 0 20 44 20 84v64c0 12-3 22-10 30H170Z",
      trunkShade: "M183 66c6 12 9 44 9 84v64c0 12-3 22-10 30h9c7-8 10-18 10-30v-64c0-40-7-84-20-84h2Z",
      barkLines: [
        "M175 106c-2 28-2 71 0 110",
        "M183 102c2 31 2 77 0 118"
      ],
      branches: [
        "M180 124C164 116 150 107 138 95",
        "M184 124C198 116 212 107 224 95",
        "M176 160C160 152 145 143 132 131",
        "M188 160C203 152 218 143 231 131",
        "M173 198C158 191 146 183 135 172",
        "M191 198C204 191 216 183 225 172"
      ],
      twigs: [
        "M138 95c-7-4-14-6-20-6",
        "M224 95c7-4 14-6 20-6",
        "M132 131c-7-3-13-4-19-4",
        "M231 131c7-3 13-4 19-4"
      ],
      crownBack: [
        "M180 58L246 150H114Z",
        "M180 98L258 196H102Z"
      ],
      crownMid: [
        "M180 78L236 162H124Z",
        "M180 122L248 214H112Z"
      ],
      crownFront: [
        "M180 100L224 172H136Z",
        "M180 148L238 236H122Z"
      ],
      highlights: [
        "M180 92L206 150H154Z"
      ],
      ornaments: [
        { tag: "ellipse", className: "living-tree-ornament cone", cx: 164, cy: 184, rx: 4, ry: 7 },
        { tag: "ellipse", className: "living-tree-ornament cone", cx: 198, cy: 205, rx: 4, ry: 7 },
        { tag: "ellipse", className: "living-tree-ornament cone", cx: 181, cy: 221, rx: 4, ry: 7 }
      ]
    }
  };

  function getScene(treeType) {
    var family = FAMILY_BY_TREE_TYPE[treeType] || "broadleaf";
    return SCENE_BY_FAMILY[family];
  }

  function renderGamificationTreeArtwork(tree, mode) {
    var safeTree = tree || {};
    var treeType = safeTree.tree_type || "oak";
    var artMode = normalizeMode(mode);
    var scene = getScene(treeType);

    return (
      "<div class=\"living-tree-art " + artMode + "\"" +
        " data-tree-type=\"" + escapeHtml(treeType) + "\"" +
        " data-stage=\"" + escapeHtml(safeTree.tree_stage || "seed") + "\"" +
        " data-bloom=\"" + escapeHtml(safeTree.bloom_state || "resting") + "\"" +
        " data-wind=\"" + escapeHtml(safeTree.wind_state || "light_breeze") + "\">" +
        "<svg class=\"living-tree-svg\" viewBox=\"0 0 360 280\" preserveAspectRatio=\"xMidYMax meet\" aria-hidden=\"true\" focusable=\"false\">" +
          "<ellipse class=\"living-tree-shadow\" cx=\"180\" cy=\"246\" rx=\"82\" ry=\"16\"></ellipse>" +
          "<path class=\"living-tree-ground-swell\" d=\"M0 214c37-12 73-14 108-6 24 6 46 18 66 36 23-13 49-19 78-17 30 2 60 16 108 53H0Z\"></path>" +
          "<path class=\"living-tree-ground-swell alt\" d=\"M0 234c43-8 84-4 118 13 21-9 45-13 71-11 34 2 69 18 111 44H0Z\"></path>" +
          "<g class=\"living-tree-seedling\">" +
            "<ellipse class=\"living-tree-seed-mound\" cx=\"180\" cy=\"246\" rx=\"34\" ry=\"10\"></ellipse>" +
            "<path class=\"living-tree-seed-shell shadow\" d=\"M176 248c0-8 5-15 12-18 8-4 18 0 22 8 4 9-2 20-12 23-11 3-22-4-22-13Z\"></path>" +
            "<path class=\"living-tree-seed-shell\" d=\"M174 246c1-7 6-13 13-16 8-3 17 1 20 9 3 8-1 17-9 20-10 3-21-2-24-13Z\"></path>" +
            "<path class=\"living-tree-sprout-stem\" d=\"M180 246c0-14 2-28 6-41\"></path>" +
            "<path class=\"living-tree-sprout-leaf\" d=\"M184 213c14-6 27-2 32 10-17 5-29 2-32-10Z\"></path>" +
            "<path class=\"living-tree-sprout-leaf\" d=\"M182 220c-14-7-27-4-33 8 17 7 29 5 33-8Z\"></path>" +
          "</g>" +
          "<g class=\"living-tree-grown\">" +
            "<g class=\"living-tree-root-group\">" + renderPathGroup(scene.roots, "living-tree-root") + "</g>" +
            "<g class=\"living-tree-trunk-sway\">" +
              "<g class=\"living-tree-trunk-group\">" +
                "<path class=\"living-tree-trunk\" d=\"" + scene.trunk + "\"></path>" +
                "<path class=\"living-tree-trunk-shade\" d=\"" + scene.trunkShade + "\"></path>" +
                renderPathGroup(scene.barkLines, "living-tree-bark-line") +
              "</g>" +
              "<g class=\"living-tree-branch-group\">" + renderPathGroup(scene.branches, "living-tree-branch") + "</g>" +
              "<g class=\"living-tree-twig-group\">" + renderPathGroup(scene.twigs, "living-tree-twig") + "</g>" +
              "<g class=\"living-tree-crown layer-back\">" + renderPathGroup(scene.crownBack, "living-tree-canopy back") + "</g>" +
              "<g class=\"living-tree-crown layer-mid\">" + renderPathGroup(scene.crownMid, "living-tree-canopy mid") + "</g>" +
              "<g class=\"living-tree-crown layer-front\">" +
                renderPathGroup(scene.crownFront, "living-tree-canopy front") +
                renderPathGroup(scene.highlights, "living-tree-highlight") +
              "</g>" +
              "<g class=\"living-tree-ornament-group\">" + renderElements(scene.ornaments) + "</g>" +
            "</g>" +
          "</g>" +
        "</svg>" +
      "</div>"
    );
  }

  function statusClass(statusLabel) {
    if (statusLabel === "completed") {
      return "is-complete";
    }
    if (statusLabel === "in_progress") {
      return "is-active";
    }
    return "is-idle";
  }

  function prettyLabel(value) {
    return String(value || "").replaceAll("_", " ");
  }

  function normalizeHierarchy(hierarchy) {
    if (!hierarchy || !Array.isArray(hierarchy.nodes)) {
      return null;
    }

    var nodes = hierarchy.nodes
      .slice()
      .sort(function (left, right) {
        return String(left.sort_key || left.id).localeCompare(String(right.sort_key || right.id));
      });

    var byDepth = {};
    nodes.forEach(function (node) {
      var depth = Number(node.depth || 0);
      if (!byDepth[depth]) {
        byDepth[depth] = [];
      }
      byDepth[depth].push(node);
    });

    return {
      rootId: hierarchy.root_id || (nodes[0] && nodes[0].id) || "",
      hasIncompleteStructure: Boolean(hierarchy.has_incomplete_structure),
      fallbackMessage: hierarchy.fallback_message || "",
      edges: Array.isArray(hierarchy.edges) ? hierarchy.edges : [],
      nodes: nodes
    };
  }

  function renderHierarchyNode(node) {
    var meta = [
      "<span class=\"tree-hierarchy-node__type\">" + escapeHtml(node.node_type) + "</span>",
      "<span class=\"tree-hierarchy-node__status\">" + escapeHtml(prettyLabel(node.status_label)) + "</span>"
    ];

    if (node.child_count) {
      meta.push("<span class=\"tree-hierarchy-node__count\">" + escapeHtml(node.child_count) + " linked</span>");
    }

    return (
      "<article class=\"tree-hierarchy-node " + statusClass(node.status_label) +
      (node.is_current_focus ? " is-current-focus" : "") +
      "\" data-node-id=\"" + escapeHtml(node.id) + "\" data-node-type=\"" + escapeHtml(node.node_type) + "\">" +
        "<h3 class=\"tree-hierarchy-node__label\">" + escapeHtml(node.label) + "</h3>" +
        "<div class=\"tree-hierarchy-node__meta\">" + meta.join("") + "</div>" +
      "</article>"
    );
  }

  function buildHierarchyTree(hierarchy) {
    var nodeMap = {};
    hierarchy.nodes.forEach(function (node) {
      nodeMap[node.id] = {
        data: node,
        children: [],
        subtreeWidth: 0,
        x: 0,
        y: 0
      };
    });

    hierarchy.edges.forEach(function (edge) {
      if (nodeMap[edge.from_node_id] && nodeMap[edge.to_node_id]) {
        nodeMap[edge.from_node_id].children.push(nodeMap[edge.to_node_id]);
      }
    });

    Object.keys(nodeMap).forEach(function (key) {
      nodeMap[key].children.sort(function (left, right) {
        return String(left.data.sort_key || left.data.id).localeCompare(String(right.data.sort_key || right.data.id));
      });
    });

    return nodeMap[hierarchy.rootId] || nodeMap[hierarchy.nodes[0].id];
  }

  function measureSubtree(node, metrics) {
    if (!node) {
      return 0;
    }

    if (!node.children.length) {
      node.subtreeWidth = metrics.nodeWidth;
      return node.subtreeWidth;
    }

    var childrenWidth = 0;
    node.children.forEach(function (child, index) {
      childrenWidth += measureSubtree(child, metrics);
      if (index < node.children.length - 1) {
        childrenWidth += metrics.siblingGap;
      }
    });

    node.subtreeWidth = Math.max(metrics.nodeWidth, childrenWidth);
    return node.subtreeWidth;
  }

  function placeSubtree(node, leftEdge, depth, metrics, placedNodes) {
    var centerX = leftEdge + (node.subtreeWidth / 2);
    node.x = centerX - (metrics.nodeWidth / 2);
    node.y = depth * metrics.levelGap;
    placedNodes.push(node);

    var childLeft = leftEdge;
    node.children.forEach(function (child) {
      placeSubtree(child, childLeft, depth + 1, metrics, placedNodes);
      childLeft += child.subtreeWidth + metrics.siblingGap;
    });
  }

  function flattenTree(root) {
    var nodes = [];
    if (!root) {
      return nodes;
    }

    var queue = [root];
    while (queue.length) {
      var current = queue.shift();
      nodes.push(current);
      current.children.forEach(function (child) {
        queue.push(child);
      });
    }
    return nodes;
  }

  function buildTreeLayout(hierarchy) {
    var root = buildHierarchyTree(hierarchy);
    if (!root) {
      return null;
    }

    var metrics = {
      nodeWidth: 190,
      nodeMinHeight: 92,
      siblingGap: 34,
      levelGap: 158,
      paddingX: 36,
      paddingY: 24
    };
    var placedNodes = [];

    measureSubtree(root, metrics);
    placeSubtree(root, metrics.paddingX, 0, metrics, placedNodes);

    var flattened = flattenTree(root);
    var maxDepth = 0;
    flattened.forEach(function (node) {
      maxDepth = Math.max(maxDepth, Number(node.data.depth || 0));
    });

    return {
      root: root,
      nodes: placedNodes,
      metrics: metrics,
      width: root.subtreeWidth + (metrics.paddingX * 2),
      height: ((maxDepth + 1) * metrics.levelGap) + metrics.paddingY + 140
    };
  }

  function renderHierarchyMarkup(layout) {
    var nodeMarkup = layout.nodes
      .map(function (node) {
        return (
          "<div class=\"tree-hierarchy-node-wrap\" style=\"left:" + node.x + "px; top:" + node.y + "px; width:" + layout.metrics.nodeWidth + "px;\">" +
            renderHierarchyNode(node.data) +
          "</div>"
        );
      })
      .join("");

    return (
      "<div class=\"tree-hierarchy-scroll\">" +
        "<div class=\"tree-hierarchy-stage\" style=\"width:" + layout.width + "px; min-height:" + layout.height + "px;\">" +
          "<svg class=\"tree-hierarchy-connectors\" aria-hidden=\"true\" focusable=\"false\"></svg>" +
          "<div class=\"tree-hierarchy-canvas\">" + nodeMarkup + "</div>" +
        "</div>" +
      "</div>"
    );
  }

  function drawHierarchyConnectors(host, hierarchy) {
    var stage = host.querySelector(".tree-hierarchy-stage");
    var svg = host.querySelector(".tree-hierarchy-connectors");
    if (!stage || !svg) {
      return;
    }

    var stageRect = stage.getBoundingClientRect();
    svg.setAttribute("width", Math.ceil(stage.scrollWidth));
    svg.setAttribute("height", Math.ceil(stage.scrollHeight));
    svg.setAttribute("viewBox", "0 0 " + Math.ceil(stage.scrollWidth) + " " + Math.ceil(stage.scrollHeight));

    var paths = [];
    hierarchy.edges.forEach(function (edge) {
      var fromNode = stage.querySelector("[data-node-id=\"" + edge.from_node_id + "\"]");
      var toNode = stage.querySelector("[data-node-id=\"" + edge.to_node_id + "\"]");
      if (!fromNode || !toNode) {
        return;
      }

      var fromRect = fromNode.getBoundingClientRect();
      var toRect = toNode.getBoundingClientRect();
      var startX = fromRect.left - stageRect.left + (fromRect.width / 2);
      var startY = fromRect.bottom - stageRect.top;
      var endX = toRect.left - stageRect.left + (toRect.width / 2);
      var endY = toRect.top - stageRect.top;
      var controlOffset = Math.max(40, (endY - startY) / 2);

      paths.push(
        "<path class=\"tree-hierarchy-connector\" d=\"M" +
          startX + " " + startY +
          " C" + startX + " " + (startY + controlOffset) +
          ", " + endX + " " + (endY - controlOffset) +
          ", " + endX + " " + endY +
        "\"></path>"
      );
    });

    svg.innerHTML = paths.join("");
  }

  function bindHierarchyResize(host, hierarchy) {
    var redraw = function () {
      window.requestAnimationFrame(function () {
        drawHierarchyConnectors(host, hierarchy);
      });
    };

    redraw();

    if (host._treeHierarchyResizeHandler) {
      window.removeEventListener("resize", host._treeHierarchyResizeHandler);
    }
    host._treeHierarchyResizeHandler = redraw;
    window.addEventListener("resize", redraw);
  }

  function renderGamificationTreeHierarchy(host, hierarchy) {
    var normalized = normalizeHierarchy(hierarchy);
    if (!host) {
      return;
    }

    if (!normalized || !normalized.nodes.length) {
      host.innerHTML = "<p class=\"tree-hierarchy-fallback\">This tree is not ready to display yet.</p>";
      return;
    }

    var layout = buildTreeLayout(normalized);
    if (!layout) {
      host.innerHTML = "<p class=\"tree-hierarchy-fallback\">This tree is not ready to display yet.</p>";
      return;
    }

    host.innerHTML = renderHierarchyMarkup(layout);
    bindHierarchyResize(host, normalized);
  }

  var MODERN_STAGE_CONFIG = {
    seed: { trunkHeight: 0, baseWidth: 0, topWidth: 0, branchDepth: 0, canopySize: 0 },
    sprout: { trunkHeight: 0, baseWidth: 0, topWidth: 0, branchDepth: 0, canopySize: 0 },
    sapling: { trunkHeight: 64, baseWidth: 16, topWidth: 7, branchDepth: 1, canopySize: 13 },
    young_tree: { trunkHeight: 102, baseWidth: 24, topWidth: 10, branchDepth: 2, canopySize: 19 },
    full_tree: { trunkHeight: 156, baseWidth: 36, topWidth: 15, branchDepth: 3, canopySize: 29 }
  };

  var MODERN_TREE_PROFILES = {
    blossom: {
      family: "orchard",
      primaryAngles: [-0.52, 0, 0.52],
      childOffsets: [-0.36, 0.34],
      taper: 0.76,
      crownWidth: 1.0,
      crownHeight: 0.92,
      lean: 4,
      blossomDots: true
    },
    jacaranda: {
      family: "orchard",
      primaryAngles: [-0.5, 0, 0.5],
      childOffsets: [-0.34, 0.36],
      taper: 0.76,
      crownWidth: 1.0,
      crownHeight: 0.94,
      lean: 2,
      blossomDots: true
    },
    maple: {
      family: "fan",
      primaryAngles: [-0.7, -0.24, 0.24, 0.7],
      childOffsets: [-0.4, 0.4],
      taper: 0.76,
      crownWidth: 1.24,
      crownHeight: 0.78,
      lean: 2
    },
    birch: {
      family: "broadleaf",
      primaryAngles: [-0.52, -0.18, 0.16, 0.5],
      childOffsets: [-0.34, 0.36],
      taper: 0.76,
      crownWidth: 0.92,
      crownHeight: 0.98,
      lean: 5
    },
    ginkgo: {
      family: "fan",
      primaryAngles: [-0.74, -0.28, 0.28, 0.74],
      childOffsets: [-0.38, 0.38],
      taper: 0.76,
      crownWidth: 1.18,
      crownHeight: 0.76,
      lean: 1
    },
    shsat: {
      family: "fan",
      primaryAngles: [-0.82, -0.3, 0.3, 0.82],
      childOffsets: [-0.42, 0.42],
      taper: 0.77,
      crownWidth: 1.28,
      crownHeight: 0.72,
      lean: 0
    },
    oak: {
      family: "broadleaf",
      primaryAngles: [-0.56, -0.14, 0.18, 0.56],
      childOffsets: [-0.4, 0.4],
      taper: 0.74,
      crownWidth: 1.08,
      crownHeight: 0.94,
      lean: -2
    },
    elm: {
      family: "broadleaf",
      primaryAngles: [-0.74, -0.22, 0.2, 0.72],
      childOffsets: [-0.32, 0.34],
      taper: 0.79,
      crownWidth: 1.28,
      crownHeight: 0.86,
      lean: -1
    },
    willow: {
      family: "willow",
      primaryAngles: [-0.22, 0.06, 0.32],
      childOffsets: [-0.16, 0.18],
      taper: 0.82,
      crownWidth: 0.82,
      crownHeight: 1.02,
      lean: 5,
      droop: 18
    },
    redwood: {
      family: "conifer",
      coniferStyle: "redwood",
      widthFactor: 0.9,
      lean: -1,
      trunkHeightBoost: 34,
      baseWidthFactor: 0.94,
      topWidthFactor: 0.66,
      tierCountOffset: 2,
      tierTopOffset: 34,
      tierSpacing: 14,
      tierBaseHeight: 18,
      tierHeightStep: 7,
      tierWidthBase: 18,
      tierWidthStep: 7,
      innerScale: 0.72,
      shoulderScale: 0.46,
      shoulderOffsetFactor: 0.34,
      spireHeight: 52
    },
    cedar: {
      family: "conifer",
      coniferStyle: "cedar",
      widthFactor: 1.14,
      lean: 2,
      trunkHeightBoost: 24,
      baseWidthFactor: 0.88,
      topWidthFactor: 0.78,
      tierCountOffset: 1,
      tierTopOffset: 28,
      tierSpacing: 16,
      tierBaseHeight: 24,
      tierHeightStep: 10,
      tierWidthBase: 28,
      tierWidthStep: 11,
      innerScale: 0.8,
      shoulderScale: 0.58,
      shoulderOffsetFactor: 0.38,
      spireHeight: 30
    }
  };

  function roundTreeNumber(value) {
    return Math.round(value * 10) / 10;
  }

  function treePointFromAngle(x, y, length, angle) {
    return {
      x: roundTreeNumber(x + (Math.sin(angle) * length)),
      y: roundTreeNumber(y - (Math.cos(angle) * length))
    };
  }

  function createSeededTreeRandom(seedValue) {
    var seed = 2166136261;
    String(seedValue || "tree").split("").forEach(function (character) {
      seed ^= character.charCodeAt(0);
      seed = Math.imul(seed, 16777619);
    });

    return function () {
      seed += 0x6D2B79F5;
      var mixed = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed);
      return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
    };
  }

  function treeEllipseMarkup(layer, x, y, rx, ry, rotation) {
    var transform = rotation
      ? " transform=\"rotate(" + roundTreeNumber(rotation) + " " + roundTreeNumber(x) + " " + roundTreeNumber(y) + ")\""
      : "";
    return (
      "<ellipse class=\"living-tree-canopy " + layer + "\" cx=\"" + roundTreeNumber(x) + "\" cy=\"" + roundTreeNumber(y) +
      "\" rx=\"" + roundTreeNumber(rx) + "\" ry=\"" + roundTreeNumber(ry) + "\"" + transform + "></ellipse>"
    );
  }

  function treeCircleMarkup(className, x, y, r) {
    return (
      "<circle class=\"" + className + "\" cx=\"" + roundTreeNumber(x) + "\" cy=\"" + roundTreeNumber(y) +
      "\" r=\"" + roundTreeNumber(r) + "\"></circle>"
    );
  }

  function treePathWithWidth(className, d, width) {
    return "<path class=\"" + className + "\" d=\"" + d + "\" style=\"stroke-width:" + roundTreeNumber(width) + "px\"></path>";
  }

  function modernTreeProfileForType(treeType) {
    return MODERN_TREE_PROFILES[treeType] || MODERN_TREE_PROFILES.oak;
  }

  function modernStageForTree(stageKey, stageProgress) {
    var stage = MODERN_STAGE_CONFIG[stageKey] || MODERN_STAGE_CONFIG.full_tree;
    var progress = Math.max(0, Math.min(1, Number(stageProgress || 0)));

    if (stageKey === "seed" || stageKey === "sprout") {
      return stage;
    }

    if (stageKey === "sapling") {
      return {
        trunkHeight: roundTreeNumber(44 + (progress * 20)),
        baseWidth: roundTreeNumber(11 + (progress * 5)),
        topWidth: roundTreeNumber(4.6 + (progress * 2.4)),
        branchDepth: 1,
        canopySize: roundTreeNumber(8.5 + (progress * 4.5))
      };
    }

    if (stageKey === "young_tree") {
      return {
        trunkHeight: roundTreeNumber(74 + (progress * 28)),
        baseWidth: roundTreeNumber(17 + (progress * 7)),
        topWidth: roundTreeNumber(6.8 + (progress * 3.2)),
        branchDepth: 2,
        canopySize: roundTreeNumber(13.5 + (progress * 5.5))
      };
    }

    if (stageKey === "full_tree") {
      return {
        trunkHeight: roundTreeNumber(126 + (progress * 30)),
        baseWidth: roundTreeNumber(29 + (progress * 7)),
        topWidth: roundTreeNumber(11.8 + (progress * 3.2)),
        branchDepth: 3,
        canopySize: roundTreeNumber(22 + (progress * 7))
      };
    }

    return stage;
  }

  function buildModernSeedling(treeType, stageKey) {
    var budClass = treeType === "blossom" || treeType === "jacaranda"
      ? "living-tree-ornament blossom"
      : "living-tree-canopy mid";

    if (stageKey === "seed") {
      return (
        "<g class=\"living-tree-seedling\">" +
          "<ellipse class=\"living-tree-seed-mound\" cx=\"180\" cy=\"252\" rx=\"32\" ry=\"10\"></ellipse>" +
          "<ellipse class=\"living-tree-seed-patch\" cx=\"180\" cy=\"251\" rx=\"27\" ry=\"10\"></ellipse>" +
          "<path class=\"living-tree-seed-patch-ridge\" d=\"M160 252c6-6 13-9 20-9 7 0 14 3 20 9\"></path>" +
          "<path class=\"living-tree-seed-patch-ridge\" d=\"M168 255c4-4 8-6 12-6 4 0 8 2 12 6\"></path>" +
          "<ellipse class=\"living-tree-seed-buried-ring\" cx=\"180\" cy=\"251\" rx=\"8\" ry=\"3.2\"></ellipse>" +
          "<path class=\"living-tree-sprout-stem\" d=\"M180 245c0-10 2-18 6-25\"></path>" +
          "<path class=\"living-tree-sprout-leaf\" d=\"M185 223c11-5 21-2 24 7-13 5-21 2-24-7Z\"></path>" +
          "<path class=\"living-tree-sprout-leaf\" d=\"M183 228c-11-5-20-2-24 7 13 5 22 2 24-7Z\"></path>" +
        "</g>"
      );
    }

    return (
      "<g class=\"living-tree-seedling\">" +
        "<ellipse class=\"living-tree-seed-mound\" cx=\"180\" cy=\"246\" rx=\"34\" ry=\"10\"></ellipse>" +
        "<path class=\"living-tree-sprout-stem\" d=\"M180 246C178 232 179 218 186 203S196 186 199 177\"></path>" +
        "<path class=\"living-tree-sprout-leaf\" d=\"M198 180c11-4 20 1 24 13-12 4-21 0-24-13Z\"></path>" +
        "<path class=\"living-tree-sprout-leaf\" d=\"M191 195c16-5 27 1 31 16-17 4-28-1-31-16Z\"></path>" +
        "<path class=\"living-tree-sprout-leaf\" d=\"M186 210c-17-6-29-1-34 14 18 5 30 0 34-14Z\"></path>" +
      "</g>"
    );
  }

  function buildModernTrunk(baseX, groundY, trunkHeight, baseWidth, topWidth, lean) {
    var topX = baseX + lean;
    var topY = groundY - trunkHeight;
    var leftBaseX = baseX - (baseWidth / 2);
    var rightBaseX = baseX + (baseWidth / 2);
    var leftTopX = topX - (topWidth / 2);
    var rightTopX = topX + (topWidth / 2);

    return {
      topX: roundTreeNumber(topX),
      topY: roundTreeNumber(topY),
      trunkPath:
        "M" + roundTreeNumber(leftBaseX) + " " + roundTreeNumber(groundY) +
        " C" + roundTreeNumber(leftBaseX - 7) + " " + roundTreeNumber(groundY - trunkHeight * 0.38) +
        " " + roundTreeNumber(leftTopX - 3) + " " + roundTreeNumber(topY + trunkHeight * 0.26) +
        " " + roundTreeNumber(leftTopX) + " " + roundTreeNumber(topY) +
        " L" + roundTreeNumber(rightTopX) + " " + roundTreeNumber(topY) +
        " C" + roundTreeNumber(rightTopX + 3) + " " + roundTreeNumber(topY + trunkHeight * 0.28) +
        " " + roundTreeNumber(rightBaseX + 7) + " " + roundTreeNumber(groundY - trunkHeight * 0.4) +
        " " + roundTreeNumber(rightBaseX) + " " + roundTreeNumber(groundY) + " Z",
      trunkShade:
        "M" + roundTreeNumber(topX + topWidth * 0.1) + " " + roundTreeNumber(topY) +
        " L" + roundTreeNumber(rightTopX) + " " + roundTreeNumber(topY) +
        " C" + roundTreeNumber(rightTopX + 2) + " " + roundTreeNumber(topY + trunkHeight * 0.28) +
        " " + roundTreeNumber(rightBaseX + 4) + " " + roundTreeNumber(groundY - trunkHeight * 0.38) +
        " " + roundTreeNumber(baseX + baseWidth * 0.2) + " " + roundTreeNumber(groundY) +
        " L" + roundTreeNumber(topX + topWidth * 0.08) + " " + roundTreeNumber(groundY) + " Z",
      barkLines: [
        "M" + roundTreeNumber(baseX - 4) + " " + roundTreeNumber(groundY - 20) +
        " Q" + roundTreeNumber(topX - 3) + " " + roundTreeNumber(topY + trunkHeight * 0.52) +
        " " + roundTreeNumber(topX - 1) + " " + roundTreeNumber(topY + 8),
        "M" + roundTreeNumber(baseX + 2) + " " + roundTreeNumber(groundY - 34) +
        " Q" + roundTreeNumber(topX + 1) + " " + roundTreeNumber(topY + trunkHeight * 0.46) +
        " " + roundTreeNumber(topX + 2) + " " + roundTreeNumber(topY + 14),
        "M" + roundTreeNumber(baseX + 7) + " " + roundTreeNumber(groundY - 16) +
        " Q" + roundTreeNumber(topX + 5) + " " + roundTreeNumber(topY + trunkHeight * 0.6) +
        " " + roundTreeNumber(topX + 4) + " " + roundTreeNumber(topY + 22)
      ],
      rootPaths: [
        "M" + roundTreeNumber(baseX - baseWidth * 0.15) + " " + roundTreeNumber(groundY) +
        " C" + roundTreeNumber(baseX - baseWidth * 0.48) + " " + roundTreeNumber(groundY + 4) +
        " " + roundTreeNumber(baseX - baseWidth * 0.78) + " " + roundTreeNumber(groundY + 10) +
        " " + roundTreeNumber(baseX - baseWidth * 1.02) + " " + roundTreeNumber(groundY + 16),
        "M" + roundTreeNumber(baseX) + " " + roundTreeNumber(groundY) +
        " C" + roundTreeNumber(baseX - 1) + " " + roundTreeNumber(groundY + 6) +
        " " + roundTreeNumber(baseX + 1) + " " + roundTreeNumber(groundY + 12) +
        " " + roundTreeNumber(baseX + 3) + " " + roundTreeNumber(groundY + 16),
        "M" + roundTreeNumber(baseX + baseWidth * 0.1) + " " + roundTreeNumber(groundY) +
        " C" + roundTreeNumber(baseX + baseWidth * 0.52) + " " + roundTreeNumber(groundY + 4) +
        " " + roundTreeNumber(baseX + baseWidth * 0.84) + " " + roundTreeNumber(groundY + 10) +
        " " + roundTreeNumber(baseX + baseWidth * 1.08) + " " + roundTreeNumber(groundY + 16)
      ]
    };
  }

  function buildModernLeafCluster(profile, layers, highlights, ornaments, x, y, size, bloomState, rng) {
    var widthScale = profile.crownWidth || 1;
    var heightScale = profile.crownHeight || 1;
    var leafSet = [
      { layer: "back", dx: -0.82, dy: 0.08, rx: 1.0, ry: 0.84, rot: -20 },
      { layer: "back", dx: 0.82, dy: 0.14, rx: 0.94, ry: 0.78, rot: 16 },
      { layer: "mid", dx: 0, dy: -0.4, rx: 1.18, ry: 0.94, rot: -4 },
      { layer: "front", dx: -0.32, dy: 0.34, rx: 0.86, ry: 0.72, rot: -8 },
      { layer: "front", dx: 0.36, dy: 0.3, rx: 0.92, ry: 0.76, rot: 10 }
    ];

    if (size >= 16) {
      leafSet = leafSet.concat([
        { layer: "back", dx: -1.08, dy: 0.18, rx: 0.88, ry: 0.72, rot: -28 },
        { layer: "back", dx: 1.05, dy: 0.2, rx: 0.84, ry: 0.7, rot: 24 },
        { layer: "mid", dx: -0.08, dy: 0.02, rx: 1.06, ry: 0.82, rot: -2 }
      ]);
    }

    if (size >= 22) {
      leafSet = leafSet.concat([
        { layer: "mid", dx: -0.62, dy: -0.08, rx: 0.94, ry: 0.76, rot: -12 },
        { layer: "mid", dx: 0.64, dy: -0.06, rx: 0.96, ry: 0.78, rot: 14 },
        { layer: "front", dx: 0, dy: 0.46, rx: 0.9, ry: 0.7, rot: 0 }
      ]);
    }

    leafSet.forEach(function (leaf, index) {
      var rx = size * leaf.rx * widthScale * (0.92 + (rng() * 0.12));
      var ry = size * leaf.ry * heightScale * (0.92 + (rng() * 0.12));
      layers[leaf.layer].push(
        treeEllipseMarkup(
          leaf.layer,
          x + (size * leaf.dx * widthScale),
          y + (size * leaf.dy * heightScale),
          rx,
          ry,
          leaf.rot + ((rng() - 0.5) * 8)
        )
      );

      if (profile.blossomDots && index >= 2) {
        ornaments.push(treeCircleMarkup("living-tree-ornament blossom", x + (size * leaf.dx * 0.72), y + (size * leaf.dy * 0.62), Math.max(3.2, size * 0.18)));
      }
    });

    highlights.push(
      "<ellipse class=\"living-tree-highlight\" cx=\"" + roundTreeNumber(x - size * 0.22) + "\" cy=\"" + roundTreeNumber(y - size * 0.48) +
      "\" rx=\"" + roundTreeNumber(size * 0.52) + "\" ry=\"" + roundTreeNumber(size * 0.28) + "\" transform=\"rotate(-18 " +
      roundTreeNumber(x - size * 0.22) + " " + roundTreeNumber(y - size * 0.48) + ")\"></ellipse>"
    );

    if (size >= 18) {
      highlights.push(
        "<ellipse class=\"living-tree-highlight\" cx=\"" + roundTreeNumber(x + size * 0.18) + "\" cy=\"" + roundTreeNumber(y - size * 0.18) +
        "\" rx=\"" + roundTreeNumber(size * 0.34) + "\" ry=\"" + roundTreeNumber(size * 0.18) + "\" transform=\"rotate(14 " +
        roundTreeNumber(x + size * 0.18) + " " + roundTreeNumber(y - size * 0.18) + ")\"></ellipse>"
      );
    }

    if (!profile.blossomDots && bloomState === "full_bloom" && profile.family !== "willow") {
      ornaments.push(treeCircleMarkup("living-tree-ornament fruit", x - size * 0.16, y + size * 0.34, Math.max(2.8, size * 0.14)));
      ornaments.push(treeCircleMarkup("living-tree-ornament fruit", x + size * 0.22, y + size * 0.2, Math.max(2.8, size * 0.14)));
    }
  }

  function buildModernSaplingLeafSpray(profile, layers, highlights, x, y, size, leafCount, rng) {
    var widthScale = profile.crownWidth || 1;
    var heightScale = profile.crownHeight || 1;
    var totalLeaves = Math.max(1, leafCount || 1);

    for (var index = 0; index < totalLeaves; index += 1) {
      var spread = totalLeaves === 1 ? 0 : (-0.9 + ((1.8 / (totalLeaves - 1)) * index));
      var leafX = roundTreeNumber(x + (Math.sin(spread) * size * 0.92 * widthScale) + ((rng() - 0.5) * 3));
      var leafY = roundTreeNumber(y - (Math.cos(spread) * size * 0.46 * heightScale) + ((rng() - 0.5) * 2.4));
      var rx = roundTreeNumber(size * (0.28 + (rng() * 0.1)) * widthScale);
      var ry = roundTreeNumber(size * (0.18 + (rng() * 0.06)) * heightScale);
      var rotation = roundTreeNumber((spread * 32) + ((rng() - 0.5) * 14));
      var layer = index === 0 || index === totalLeaves - 1 ? "back" : "front";

      layers[layer].push(
        treeEllipseMarkup(layer, leafX, leafY, rx, ry, rotation)
      );
    }

    highlights.push(
      "<ellipse class=\"living-tree-highlight\" cx=\"" + roundTreeNumber(x - size * 0.14) + "\" cy=\"" + roundTreeNumber(y - size * 0.5) +
      "\" rx=\"" + roundTreeNumber(size * 0.28) + "\" ry=\"" + roundTreeNumber(size * 0.14) + "\" transform=\"rotate(-18 " +
      roundTreeNumber(x - size * 0.14) + " " + roundTreeNumber(y - size * 0.5) + ")\"></ellipse>"
    );
  }

  function buildModernSaplingScene(profile, stageProgress, bloomState, rng) {
    var progress = Math.max(0, Math.min(1, Number(stageProgress || 0)));
    var growthProgress = Math.pow(progress, 2);
    var trunkHeight = roundTreeNumber(58 + (growthProgress * 18));
    var baseWidth = roundTreeNumber(6.2 + (growthProgress * 2.2));
    var topWidth = roundTreeNumber(2 + (growthProgress * 0.9));
    var lean = (profile.lean || 0) * 0.42 + ((rng() - 0.5) * 2);
    var trunk = buildModernTrunk(180, 244, trunkHeight, baseWidth, topWidth, lean);
    var soil = buildModernSoilMound(180, 244, 44 + (growthProgress * 8), 13);
    var layers = { back: [], mid: [], front: [] };
    var highlights = [];
    var branches = [];
    var ornaments = [];
    var topX = trunk.topX;
    var topY = trunk.topY + 4;
    var totalLeaves = 1 + Math.round(growthProgress * 3);
    var twigSpecs = [
      { angle: -0.42, length: roundTreeNumber(10 + (growthProgress * 7)), width: 2.8, leafCount: totalLeaves >= 3 ? 1 : 0 },
      { angle: -0.04, length: roundTreeNumber(14 + (growthProgress * 9)), width: 3.1, leafCount: totalLeaves >= 4 ? 2 : 1 },
      { angle: 0.38, length: roundTreeNumber(10 + (growthProgress * 7)), width: 2.8, leafCount: totalLeaves >= 2 ? 1 : 0 }
    ];

    twigSpecs.forEach(function (twig, index) {
      if (twig.leafCount <= 0) {
        return;
      }
      var finalAngle = twig.angle + ((rng() - 0.5) * 0.12);
      var endPoint = treePointFromAngle(topX, topY + (index * 2), twig.length, finalAngle);
      var controlX = roundTreeNumber(topX + (Math.sin(finalAngle) * twig.length * 0.42));
      var controlY = roundTreeNumber(topY - (Math.cos(finalAngle) * twig.length * 0.42) - 2);

      branches.push(
        treePathWithWidth(
          "living-tree-twig",
          "M" + roundTreeNumber(topX) + " " + roundTreeNumber(topY + (index * 2)) +
          " Q" + controlX + " " + controlY + " " + endPoint.x + " " + endPoint.y,
          twig.width
        )
      );

      buildModernSaplingLeafSpray(
        profile,
        layers,
        highlights,
        endPoint.x,
        endPoint.y,
        7.4 + (growthProgress * 2.2),
        twig.leafCount,
        rng
      );
    });

    return (
      soil +
      "<g class=\"living-tree-trunk-sway\">" +
        "<g class=\"living-tree-root-group\">" + trunk.rootPaths.slice(0, 2).map(function (path) {
          return treePathWithWidth("living-tree-root", path, 3.8);
        }).join("") + "</g>" +
        "<g class=\"living-tree-trunk-group\">" +
          "<path class=\"living-tree-trunk\" d=\"" + trunk.trunkPath + "\"></path>" +
          "<path class=\"living-tree-trunk-shade\" d=\"" + trunk.trunkShade + "\"></path>" +
          trunk.barkLines.slice(0, 2).map(function (path) { return treePathWithWidth("living-tree-bark-line", path, 2.4); }).join("") +
        "</g>" +
        "<g class=\"living-tree-branch-group\">" + branches.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-back\">" + layers.back.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-mid\">" + layers.mid.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-front\">" + layers.front.join("") + highlights.join("") + "</g>" +
        "<g class=\"living-tree-ornament-group\">" + ornaments.join("") + "</g>" +
      "</g>"
    );
  }

  function buildModernConiferTierPath(style, centerX, topY, halfWidth, tierHeight, scale) {
    var sizeScale = scale || 1;
    var cx = roundTreeNumber(centerX);
    var top = roundTreeNumber(topY);
    var width = roundTreeNumber(halfWidth * sizeScale);
    var height = roundTreeNumber(tierHeight * (0.88 + (sizeScale * 0.12)));

    if (style === "redwood") {
      return (
        "M" + roundTreeNumber(cx - width * 0.24) + " " + roundTreeNumber(top + height * 0.1) +
        " Q" + roundTreeNumber(cx - width * 0.08) + " " + roundTreeNumber(top - height * 0.34) +
        " " + cx + " " + roundTreeNumber(top - height * 0.58) +
        " Q" + roundTreeNumber(cx + width * 0.08) + " " + roundTreeNumber(top - height * 0.34) +
        " " + roundTreeNumber(cx + width * 0.24) + " " + roundTreeNumber(top + height * 0.1) +
        " C" + roundTreeNumber(cx + width * 0.52) + " " + roundTreeNumber(top + height * 0.14) +
        " " + roundTreeNumber(cx + width * 0.72) + " " + roundTreeNumber(top + height * 0.3) +
        " " + roundTreeNumber(cx + width * 0.72) + " " + roundTreeNumber(top + height * 0.52) +
        " Q" + roundTreeNumber(cx + width * 0.56) + " " + roundTreeNumber(top + height * 0.5) +
        " " + roundTreeNumber(cx + width * 0.36) + " " + roundTreeNumber(top + height * 0.66) +
        " Q" + roundTreeNumber(cx + width * 0.18) + " " + roundTreeNumber(top + height * 0.84) +
        " " + cx + " " + roundTreeNumber(top + height * 0.74) +
        " Q" + roundTreeNumber(cx - width * 0.18) + " " + roundTreeNumber(top + height * 0.84) +
        " " + roundTreeNumber(cx - width * 0.36) + " " + roundTreeNumber(top + height * 0.66) +
        " Q" + roundTreeNumber(cx - width * 0.56) + " " + roundTreeNumber(top + height * 0.5) +
        " " + roundTreeNumber(cx - width * 0.72) + " " + roundTreeNumber(top + height * 0.52) +
        " C" + roundTreeNumber(cx - width * 0.72) + " " + roundTreeNumber(top + height * 0.3) +
        " " + roundTreeNumber(cx - width * 0.52) + " " + roundTreeNumber(top + height * 0.14) +
        " " + roundTreeNumber(cx - width * 0.24) + " " + roundTreeNumber(top + height * 0.1) + "Z"
      );
    }

    return (
      "M" + roundTreeNumber(cx - width * 0.68) + " " + roundTreeNumber(top + height * 0.18) +
      " Q" + roundTreeNumber(cx - width * 0.24) + " " + roundTreeNumber(top - height * 0.28) +
      " " + cx + " " + roundTreeNumber(top - height * 0.18) +
      " Q" + roundTreeNumber(cx + width * 0.24) + " " + roundTreeNumber(top - height * 0.28) +
      " " + roundTreeNumber(cx + width * 0.68) + " " + roundTreeNumber(top + height * 0.18) +
      " C" + roundTreeNumber(cx + width * 0.94) + " " + roundTreeNumber(top + height * 0.24) +
      " " + roundTreeNumber(cx + width * 1.02) + " " + roundTreeNumber(top + height * 0.44) +
      " " + roundTreeNumber(cx + width * 0.84) + " " + roundTreeNumber(top + height * 0.68) +
      " Q" + roundTreeNumber(cx + width * 0.54) + " " + roundTreeNumber(top + height * 0.64) +
      " " + roundTreeNumber(cx + width * 0.34) + " " + roundTreeNumber(top + height * 0.8) +
      " Q" + roundTreeNumber(cx + width * 0.12) + " " + roundTreeNumber(top + height * 0.96) +
      " " + cx + " " + roundTreeNumber(top + height * 0.82) +
      " Q" + roundTreeNumber(cx - width * 0.12) + " " + roundTreeNumber(top + height * 0.96) +
      " " + roundTreeNumber(cx - width * 0.34) + " " + roundTreeNumber(top + height * 0.8) +
      " Q" + roundTreeNumber(cx - width * 0.54) + " " + roundTreeNumber(top + height * 0.64) +
      " " + roundTreeNumber(cx - width * 0.84) + " " + roundTreeNumber(top + height * 0.68) +
      " C" + roundTreeNumber(cx - width * 1.02) + " " + roundTreeNumber(top + height * 0.44) +
      " " + roundTreeNumber(cx - width * 0.94) + " " + roundTreeNumber(top + height * 0.24) +
      " " + roundTreeNumber(cx - width * 0.68) + " " + roundTreeNumber(top + height * 0.18) + "Z"
    );
  }

  function buildModernConiferBranchPath(startX, startY, endX, endY, sideBend, dip) {
    var controlX = roundTreeNumber((startX + endX) / 2 + sideBend);
    var controlY = roundTreeNumber(Math.min(startY, endY) - dip);
    return (
      "M" + roundTreeNumber(startX) + " " + roundTreeNumber(startY) +
      " Q" + controlX + " " + controlY + " " + roundTreeNumber(endX) + " " + roundTreeNumber(endY)
    );
  }

  function buildModernConiferSpirePath(centerX, topY, spireHeight, baseWidth) {
    var cx = roundTreeNumber(centerX);
    var baseY = roundTreeNumber(topY + 12);
    var tipY = roundTreeNumber(topY - spireHeight);
    var width = roundTreeNumber(baseWidth);
    return (
      "M" + roundTreeNumber(cx - width * 0.52) + " " + baseY +
      " Q" + cx + " " + tipY + " " + roundTreeNumber(cx + width * 0.52) + " " + baseY +
      " Q" + cx + " " + roundTreeNumber(baseY + width * 0.34) + " " + roundTreeNumber(cx - width * 0.52) + " " + baseY + "Z"
    );
  }

  function buildModernSoilMound(baseX, groundY, width, height) {
    var halfWidth = roundTreeNumber(width / 2);
    var moundTopY = roundTreeNumber(groundY - height * 0.52);
    return (
      "<g class=\"living-tree-soil-group\">" +
        "<ellipse class=\"living-tree-soil-shadow\" cx=\"" + roundTreeNumber(baseX) + "\" cy=\"" + roundTreeNumber(groundY + 6) + "\" rx=\"" + roundTreeNumber(width * 0.34) + "\" ry=\"" + roundTreeNumber(height * 0.34) + "\"></ellipse>" +
        "<path class=\"living-tree-soil\" d=\"M" + roundTreeNumber(baseX - halfWidth) + " " + roundTreeNumber(groundY + 6) +
          " C" + roundTreeNumber(baseX - width * 0.36) + " " + roundTreeNumber(moundTopY) +
          " " + roundTreeNumber(baseX + width * 0.36) + " " + roundTreeNumber(moundTopY) +
          " " + roundTreeNumber(baseX + halfWidth) + " " + roundTreeNumber(groundY + 6) +
          " Q" + roundTreeNumber(baseX) + " " + roundTreeNumber(groundY + height * 0.92) +
          " " + roundTreeNumber(baseX - halfWidth) + " " + roundTreeNumber(groundY + 6) + "Z\"></path>" +
        "<path class=\"living-tree-soil-ridge\" d=\"M" + roundTreeNumber(baseX - width * 0.28) + " " + roundTreeNumber(groundY + 2) +
          " Q" + roundTreeNumber(baseX) + " " + roundTreeNumber(moundTopY + 2) +
          " " + roundTreeNumber(baseX + width * 0.28) + " " + roundTreeNumber(groundY + 2) + "\"></path>" +
      "</g>"
    );
  }

  function buildModernGrassBlade(centerX, baseY, height, lean, width, className) {
    var cx = roundTreeNumber(centerX);
    var by = roundTreeNumber(baseY);
    var tipX = roundTreeNumber(centerX + lean);
    var tipY = roundTreeNumber(baseY - height);
    var bladeWidth = roundTreeNumber(width);
    return (
      "<path class=\"" + className + "\" d=\"M" + roundTreeNumber(cx - bladeWidth * 0.5) + " " + by +
      " C" + roundTreeNumber(cx - bladeWidth * 0.75) + " " + roundTreeNumber(by - height * 0.3) +
      " " + roundTreeNumber(cx - bladeWidth * 0.18) + " " + roundTreeNumber(by - height * 0.7) +
      " " + tipX + " " + tipY +
      " C" + roundTreeNumber(cx + bladeWidth * 0.18) + " " + roundTreeNumber(by - height * 0.66) +
      " " + roundTreeNumber(cx + bladeWidth * 0.7) + " " + roundTreeNumber(by - height * 0.28) +
      " " + roundTreeNumber(cx + bladeWidth * 0.5) + " " + by + " Z\"></path>"
    );
  }

  function buildModernGrassTuft(centerX, baseY, bladeHeight, bladeSpread, className) {
    var blades = [];
    var offsets = [
      { x: -bladeSpread * 0.58, lean: -bladeSpread * 0.52, h: bladeHeight * 0.82, w: 2.8 },
      { x: -bladeSpread * 0.26, lean: -bladeSpread * 0.22, h: bladeHeight * 0.96, w: 3.2 },
      { x: 0, lean: 0, h: bladeHeight * 1.08, w: 3.4 },
      { x: bladeSpread * 0.24, lean: bladeSpread * 0.26, h: bladeHeight * 0.94, w: 3.1 },
      { x: bladeSpread * 0.56, lean: bladeSpread * 0.56, h: bladeHeight * 0.8, w: 2.7 }
    ];

    offsets.forEach(function (blade) {
      blades.push(
        buildModernGrassBlade(
          centerX + blade.x,
          baseY,
          blade.h,
          blade.lean,
          blade.w,
          className
        )
      );
    });

    return blades.join("");
  }

  function buildModernGrassLayers() {
    var backTufts = [
      { x: -92, y: 255, h: 13, s: 8 },
      { x: -44, y: 256, h: 16, s: 9 },
      { x: 4, y: 255, h: 14, s: 8 },
      { x: 48, y: 255, h: 14, s: 8 },
      { x: 92, y: 255, h: 16, s: 9 },
      { x: 134, y: 256, h: 12, s: 7 },
      { x: 182, y: 255, h: 14, s: 8 },
      { x: 226, y: 256, h: 13, s: 8 },
      { x: 278, y: 255, h: 16, s: 9 },
      { x: 320, y: 256, h: 12, s: 7 },
      { x: 366, y: 255, h: 14, s: 8 },
      { x: 412, y: 256, h: 16, s: 9 },
      { x: 456, y: 255, h: 13, s: 8 }
    ];
    var frontTufts = [
      { x: -70, y: 259, h: 18, s: 10 },
      { x: -24, y: 258, h: 16, s: 9 },
      { x: 22, y: 259, h: 19, s: 10 },
      { x: 68, y: 259, h: 20, s: 11 },
      { x: 118, y: 258, h: 17, s: 9 },
      { x: 156, y: 259, h: 15, s: 8 },
      { x: 206, y: 259, h: 18, s: 10 },
      { x: 248, y: 258, h: 16, s: 8 },
      { x: 292, y: 259, h: 19, s: 10 },
      { x: 338, y: 258, h: 16, s: 8 },
      { x: 384, y: 259, h: 18, s: 10 },
      { x: 430, y: 258, h: 17, s: 9 },
      { x: 474, y: 259, h: 19, s: 10 }
    ];

    return (
      "<g class=\"living-tree-grass-layer back\">" +
        backTufts.map(function (tuft) {
          return buildModernGrassTuft(tuft.x, tuft.y, tuft.h, tuft.s, "living-tree-grass back");
        }).join("") +
      "</g>" +
      "<g class=\"living-tree-grass-layer front\">" +
        frontTufts.map(function (tuft) {
          return buildModernGrassTuft(tuft.x, tuft.y, tuft.h, tuft.s, "living-tree-grass front");
        }).join("") +
      "</g>"
    );
  }

  function buildModernLandscapeBackdrop() {
    return (
      "<path class=\"living-tree-distant-ridge\" d=\"M-140 206c34-14 68-19 101-15 30 3 58 15 84 35 31-17 63-23 96-20 31 2 60 14 87 33 29-15 59-20 90-17 32 3 63 15 93 36 28-13 56-17 87-14 23 3 45 11 72 26V280H-140Z\"></path>" +
      "<path class=\"living-tree-distant-ridge alt\" d=\"M-140 220c37-10 73-12 106-7 28 4 53 14 76 30 26-14 54-19 84-17 32 2 61 12 89 29 28-13 57-18 87-15 33 3 65 15 96 33 27-11 56-14 87-10 25 3 47 10 75 24V280H-140Z\"></path>" +
      "<path class=\"living-tree-ground-swell\" d=\"M-140 228c37-11 73-14 108-10 31 4 59 15 84 32 29-14 60-20 93-17 31 2 60 13 88 32 26-13 55-17 86-14 35 3 71 15 114 40V280H-140Z\"></path>" +
      "<path class=\"living-tree-ground-swell alt\" d=\"M-140 242c41-7 79-8 113-3 31 4 58 13 81 27 24-10 50-14 79-12 31 2 59 10 86 25 28-9 57-10 88-6 34 5 68 17 101 35V280H-140Z\"></path>" +
      buildModernGrassLayers()
    );
  }

  function buildModernBroadleafScene(profile, stageKey, stageProgress, bloomState, rng) {
    var stage = modernStageForTree(stageKey, stageProgress);
    var trunk = buildModernTrunk(180, 244, stage.trunkHeight, stage.baseWidth, stage.topWidth, profile.lean + ((rng() - 0.5) * 4));
    var soil = buildModernSoilMound(180, 244, Math.max(62, stage.baseWidth * 3.6), 22);
    var layers = { back: [], mid: [], front: [] };
    var highlights = [];
    var ornaments = [];
    var branches = [];
    var curtains = [];

    function addWillowCurtain(x, y, size) {
      if (profile.family !== "willow") {
        return;
      }
      var curtainCount = 2 + Math.floor(rng() * 2);
      for (var index = 0; index < curtainCount; index += 1) {
        var curtainX = x + ((index - 0.5) * size * 0.3) + ((rng() - 0.5) * 6);
        var curtainStartY = y - size * 0.24;
        var curtainEndY = y + size * (2.6 + rng());
        var animationDelay = "-" + roundTreeNumber(rng() * 2.8) + "s";
        var animationDuration = roundTreeNumber(4.8 + (rng() * 1.4)) + "s";
        curtains.push(
          "<g class=\"living-tree-curtain-wrap\" style=\"transform-origin:" + roundTreeNumber(curtainX) + "px " + roundTreeNumber(curtainStartY) +
          "px; animation-delay:" + animationDelay + "; animation-duration:" + animationDuration + ";\">" +
            "<path class=\"living-tree-curtain\" d=\"M" + roundTreeNumber(curtainX) + " " + roundTreeNumber(curtainStartY) +
            " Q" + roundTreeNumber(curtainX - 5 + (rng() * 10)) + " " + roundTreeNumber(y + size * 1.1) +
            " " + roundTreeNumber(curtainX + (rng() - 0.5) * 8) + " " + roundTreeNumber(curtainEndY) + "\"></path>" +
          "</g>"
        );
      }
    }

    function addBranch(startX, startY, length, angle, width, depth) {
      var finalAngle = angle + ((rng() - 0.5) * 0.16);
      var endPoint = treePointFromAngle(startX, startY, length, finalAngle);
      if (profile.family === "willow") {
        endPoint.y = roundTreeNumber(endPoint.y + (profile.droop * (0.5 + depth * 0.32)));
      }

      var controlX = roundTreeNumber(startX + (Math.sin(finalAngle) * length * 0.42) + ((rng() - 0.5) * length * 0.14));
      var controlY = roundTreeNumber(startY - (Math.cos(finalAngle) * length * 0.42) + (profile.family === "willow" ? length * 0.12 : -length * 0.04));
      branches.push(
        treePathWithWidth(
          width < 4.5 ? "living-tree-twig" : "living-tree-branch",
          "M" + roundTreeNumber(startX) + " " + roundTreeNumber(startY) +
          " Q" + controlX + " " + controlY + " " + endPoint.x + " " + endPoint.y,
          width
        )
      );

      if (depth >= stage.branchDepth) {
        buildModernLeafCluster(profile, layers, highlights, ornaments, endPoint.x, endPoint.y, stage.canopySize * (0.9 + (rng() * 0.22)), bloomState, rng);
        addWillowCurtain(endPoint.x, endPoint.y, stage.canopySize);
        return;
      }

      var childOffsets = profile.childOffsets;
      var nextLength = length * profile.taper * (0.94 + (rng() * 0.1));
      var nextWidth = width * 0.72;
      childOffsets.forEach(function (offset, index) {
        var extraLength = profile.family === "fan" && index === 0 ? 1.02 : 1;
        addBranch(endPoint.x, endPoint.y, nextLength * extraLength, finalAngle + offset, nextWidth, depth + 1);
      });
    }

    profile.primaryAngles.forEach(function (angle, index) {
      var firstLength = stage.trunkHeight * (0.52 - (index * 0.03) + (profile.family === "fan" ? 0.02 : 0));
      var width = Math.max(4.2, stage.baseWidth * 0.42 - (index * 0.6));
      addBranch(trunk.topX, trunk.topY + 4, firstLength, angle, width, 0);
    });

    return (
      soil +
      "<g class=\"living-tree-trunk-sway\">" +
        "<g class=\"living-tree-root-group\">" + trunk.rootPaths.map(function (path) {
          return treePathWithWidth("living-tree-root", path, 5.6);
        }).join("") + "</g>" +
        "<g class=\"living-tree-trunk-group\">" +
          "<path class=\"living-tree-trunk\" d=\"" + trunk.trunkPath + "\"></path>" +
          "<path class=\"living-tree-trunk-shade\" d=\"" + trunk.trunkShade + "\"></path>" +
          trunk.barkLines.map(function (path) { return treePathWithWidth("living-tree-bark-line", path, 3.2); }).join("") +
        "</g>" +
        "<g class=\"living-tree-branch-group\">" + branches.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-back\">" + layers.back.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-mid\">" + layers.mid.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-front\">" + layers.front.join("") + highlights.join("") + "</g>" +
        (curtains.length ? "<g class=\"living-tree-ornament-group\">" + curtains.join("") + "</g>" : "") +
        (ornaments.length ? "<g class=\"living-tree-ornament-group\">" + ornaments.join("") + "</g>" : "") +
      "</g>"
    );
  }

  function buildModernConiferScene(profile, stageKey, stageProgress, bloomState, rng) {
    var stage = modernStageForTree(stageKey, stageProgress);
    var trunk = buildModernTrunk(
      180,
      244,
      stage.trunkHeight + (profile.trunkHeightBoost || 10),
      stage.baseWidth * (profile.baseWidthFactor || 0.84),
      stage.topWidth * (profile.topWidthFactor || 0.84),
      (profile.lean || 0) + ((rng() - 0.5) * 1.6)
    );
    var tierCount = Math.max(3, stage.branchDepth + 2 + (profile.tierCountOffset || 0));
    var tiers = { back: [], mid: [], front: [] };
    var highlights = [];
    var ornaments = [];
    var branches = [];
    var tierMetrics = [];
    var widthFactor = profile.widthFactor || 1;
    var coniferStyle = profile.coniferStyle || "cedar";
    var tierSpacing = profile.tierSpacing || 22;
    var tierTopOffset = profile.tierTopOffset || 12;
    var tierBaseHeight = profile.tierBaseHeight || 28;
    var tierHeightStep = profile.tierHeightStep || 12;
    var tierWidthBase = profile.tierWidthBase || 28;
    var tierWidthStep = profile.tierWidthStep || 12;
    var innerScale = profile.innerScale || 0.72;
    var shoulderScale = profile.shoulderScale || 0.48;
    var shoulderOffsetFactor = profile.shoulderOffsetFactor || 0.34;
    var soil = buildModernSoilMound(180, 244, Math.max(66, stage.baseWidth * 3.4), 20);

    for (var index = 0; index < tierCount; index += 1) {
      var ratio = (index + 1) / tierCount;
      var topY = roundTreeNumber(trunk.topY - tierTopOffset + (index * tierSpacing));
      var tierHeight = roundTreeNumber(tierBaseHeight + (ratio * tierHeightStep));
      var halfWidth = roundTreeNumber((tierWidthBase + (ratio * tierWidthStep * 3.1)) * widthFactor);
      var outerLayer = ratio < 0.34 ? "back" : (ratio < 0.7 ? "mid" : "front");
      tierMetrics.push({
        ratio: ratio,
        topY: topY,
        height: tierHeight,
        halfWidth: halfWidth
      });
      var outerPath = buildModernConiferTierPath(coniferStyle, 180, topY, halfWidth, tierHeight, 1);
      tiers[outerLayer].push("<path class=\"living-tree-canopy " + outerLayer + "\" d=\"" + outerPath + "\"></path>");

      var innerPath = buildModernConiferTierPath(
        coniferStyle,
        180,
        topY + (tierHeight * 0.08),
        halfWidth * innerScale,
        tierHeight * 0.82,
        0.94
      );
      tiers[ratio < 0.55 ? "mid" : "front"].push("<path class=\"living-tree-canopy " + (ratio < 0.55 ? "mid" : "front") + "\" d=\"" + innerPath + "\"></path>");

      if (ratio > 0.28) {
        var shoulderOffset = halfWidth * shoulderOffsetFactor;
        var shoulderWidth = halfWidth * shoulderScale;
        var shoulderHeight = tierHeight * (coniferStyle === "redwood" ? 0.62 : 0.74);
        tiers[outerLayer].push(
          "<path class=\"living-tree-canopy " + outerLayer + "\" d=\"" +
          buildModernConiferTierPath(coniferStyle, 180 - shoulderOffset, topY + (tierHeight * 0.12), shoulderWidth, shoulderHeight, 0.88) +
          "\"></path>"
        );
        tiers[outerLayer].push(
          "<path class=\"living-tree-canopy " + outerLayer + "\" d=\"" +
          buildModernConiferTierPath(coniferStyle, 180 + shoulderOffset, topY + (tierHeight * 0.12), shoulderWidth, shoulderHeight, 0.88) +
          "\"></path>"
        );
      }

      if (index <= 2) {
        highlights.push(
          "<path class=\"living-tree-highlight\" d=\"" +
          buildModernConiferTierPath(coniferStyle, 180, topY + (tierHeight * 0.08), halfWidth * 0.34, tierHeight * 0.34, 0.82) +
          "\"></path>"
        );
      }
    }

    tierMetrics.forEach(function (tier, index) {
      if (tier.ratio < 0.2) {
        return;
      }

      var branchStartY = roundTreeNumber(Math.min(238, trunk.topY + 18 + (index * tierSpacing * 0.72)));
      var branchEndY = roundTreeNumber(tier.topY + tier.height * (coniferStyle === "redwood" ? 0.5 : 0.58));
      var spread = roundTreeNumber(tier.halfWidth * (coniferStyle === "redwood" ? 0.68 : 0.82));
      var branchWidth = roundTreeNumber(Math.max(3.8, stage.topWidth * 0.62 + ((1 - tier.ratio) * 2.4)));
      var branchDip = coniferStyle === "redwood" ? 6 : 3;

      [-1, 1].forEach(function (direction) {
        var startX = roundTreeNumber(180 + (direction * Math.min(7, 2 + (index * 0.7))));
        var endX = roundTreeNumber(180 + (direction * spread));
        branches.push(
          treePathWithWidth(
            branchWidth < 4.8 ? "living-tree-twig" : "living-tree-branch",
            buildModernConiferBranchPath(
              startX,
              branchStartY,
              endX,
              branchEndY,
              direction * tier.halfWidth * 0.12,
              branchDip
            ),
            branchWidth
          )
        );

        if (tier.ratio > 0.34) {
          var twigStartX = roundTreeNumber(180 + (direction * spread * 0.44));
          var twigStartY = roundTreeNumber(branchStartY + ((branchEndY - branchStartY) * 0.56));
          var twigEndX = roundTreeNumber(180 + (direction * tier.halfWidth * (coniferStyle === "redwood" ? 0.9 : 1.02)));
          var twigEndY = roundTreeNumber(tier.topY + tier.height * (coniferStyle === "redwood" ? 0.34 : 0.4));
          branches.push(
            treePathWithWidth(
              "living-tree-twig",
              buildModernConiferBranchPath(
                twigStartX,
                twigStartY,
                twigEndX,
                twigEndY,
                direction * 5,
                coniferStyle === "redwood" ? 2 : 1
              ),
              3.6
            )
          );
        }
      });
    });

    tiers.back.unshift(
      "<path class=\"living-tree-canopy back\" d=\"" +
      buildModernConiferSpirePath(180, trunk.topY - 2, profile.spireHeight || 20, 12 * widthFactor) +
      "\"></path>"
    );
    highlights.push(
      "<path class=\"living-tree-highlight\" d=\"" +
      buildModernConiferSpirePath(180, trunk.topY + 3, Math.max(12, (profile.spireHeight || 20) * 0.54), 8 * widthFactor) +
      "\"></path>"
    );

    return (
      soil +
      "<g class=\"living-tree-trunk-sway\">" +
        "<g class=\"living-tree-root-group\">" + trunk.rootPaths.map(function (path) {
          return treePathWithWidth("living-tree-root", path, 5.4);
        }).join("") + "</g>" +
        "<g class=\"living-tree-trunk-group\">" +
          "<path class=\"living-tree-trunk\" d=\"" + trunk.trunkPath + "\"></path>" +
          "<path class=\"living-tree-trunk-shade\" d=\"" + trunk.trunkShade + "\"></path>" +
          trunk.barkLines.slice(0, 2).map(function (path) { return treePathWithWidth("living-tree-bark-line", path, 3.1); }).join("") +
        "</g>" +
        "<g class=\"living-tree-crown layer-back\">" + tiers.back.join("") + "</g>" +
        "<g class=\"living-tree-branch-group\">" + branches.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-mid\">" + tiers.mid.join("") + "</g>" +
        "<g class=\"living-tree-crown layer-front\">" + tiers.front.join("") + highlights.join("") + "</g>" +
        "<g class=\"living-tree-ornament-group\">" + ornaments.join("") + "</g>" +
      "</g>"
    );
  }

  function sceneSettingsForTree(stageKey, artMode, stageProgress) {
    var progress = Math.max(0, Math.min(1, Number(stageProgress || 0)));

    function viewBoxString(x, y, width, height) {
      return [
        roundTreeNumber(x),
        roundTreeNumber(y),
        roundTreeNumber(width),
        roundTreeNumber(height)
      ].join(" ");
    }

    if (artMode !== "detail") {
      return {
        viewBox: "0 -90 360 370",
        aspectRatio: "xMidYMid meet"
      };
    }

    if (stageKey === "seed") {
      return {
        viewBox: "61 116 238 180",
        aspectRatio: "xMidYMax meet"
      };
    }

    if (stageKey === "sprout") {
      return {
        viewBox: "60 92 240 182",
        aspectRatio: "xMidYMax meet"
      };
    }

    if (stageKey === "sapling") {
      var saplingWidth = 124 + (progress * 52);
      var saplingHeight = saplingWidth / 1.325;
      return {
        viewBox: viewBoxString(
          180 - (saplingWidth / 2),
          152 - (progress * 26),
          saplingWidth,
          saplingHeight
        ),
        aspectRatio: "xMidYMax meet"
      };
    }

    if (stageKey === "young_tree") {
      var youngTreeWidth = 176 + (progress * 68);
      var youngTreeHeight = youngTreeWidth / 1.325;
      return {
        viewBox: viewBoxString(
          180 - (youngTreeWidth / 2),
          120 - (progress * 22),
          youngTreeWidth,
          youngTreeHeight
        ),
        aspectRatio: "xMidYMax meet"
      };
    }

    return {
      viewBox: "-85 -115 530 400",
      aspectRatio: "xMidYMax meet"
    };
  }

  function buildModernTreeArtwork(tree, mode) {
    var safeTree = tree || {};
    var treeType = safeTree.tree_type || "oak";
    var stageKey = safeTree.tree_stage || "seed";
    var artMode = normalizeMode(mode);
    var bloomState = safeTree.bloom_state || "resting";
    var stageProgress = Number(safeTree.stage_progress);
    if (Number.isNaN(stageProgress)) {
      stageProgress = 0;
    }
    stageProgress = Math.max(0, Math.min(1, stageProgress));
    var sceneSettings = sceneSettingsForTree(stageKey, artMode, stageProgress);
    var sceneViewBox = sceneSettings.viewBox;
    var sceneAspectRatio = sceneSettings.aspectRatio;
    var profile = modernTreeProfileForType(treeType);
    var rng = createSeededTreeRandom([
      treeType,
      stageKey,
      bloomState,
      artMode,
      safeTree.grade_level || safeTree.grade_label || ""
    ].join("|"));

    var sceneMarkup = (stageKey === "seed" || stageKey === "sprout")
      ? buildModernSeedling(treeType, stageKey)
      : (
        "<g class=\"living-tree-grown\">" +
          (
            stageKey === "sapling" && profile.family !== "conifer"
              ? buildModernSaplingScene(profile, stageProgress, bloomState, rng)
              : profile.family === "conifer"
              ? buildModernConiferScene(profile, stageKey, stageProgress, bloomState, rng)
              : buildModernBroadleafScene(profile, stageKey, stageProgress, bloomState, rng)
          ) +
        "</g>"
      );

    return (
      "<div class=\"living-tree-art " + artMode + "\"" +
        " data-tree-type=\"" + escapeHtml(treeType) + "\"" +
        " data-stage=\"" + escapeHtml(stageKey) + "\"" +
        " data-bloom=\"" + escapeHtml(bloomState) + "\"" +
        " style=\"--stage-progress:" + roundTreeNumber(stageProgress) + ";\"" +
        " data-wind=\"" + escapeHtml(safeTree.wind_state || "light_breeze") + "\">" +
        "<svg class=\"living-tree-svg\" viewBox=\"" + sceneViewBox + "\" preserveAspectRatio=\"" + sceneAspectRatio + "\" aria-hidden=\"true\" focusable=\"false\">" +
          "<ellipse class=\"living-tree-shadow\" cx=\"180\" cy=\"246\" rx=\"84\" ry=\"16\"></ellipse>" +
          buildModernLandscapeBackdrop() +
          sceneMarkup +
        "</svg>" +
      "</div>"
    );
  }

  function renderGamificationTreeArtwork(tree, mode) {
    return buildModernTreeArtwork(tree, mode);
  }

  window.renderGamificationTreeArtwork = renderGamificationTreeArtwork;
  window.renderGamificationTreeHierarchy = renderGamificationTreeHierarchy;
})();
