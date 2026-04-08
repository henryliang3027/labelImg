#!/usr/bin/env python
# -*- coding: utf8 -*-
import codecs
import os
import re

from libs.constants import DEFAULT_ENCODING


def find_data_yaml(start_dir):
    """Walk up the directory tree from start_dir to find data.yaml."""
    current = os.path.abspath(start_dir)
    for _ in range(6):
        candidate = os.path.join(current, 'data.yaml')
        if os.path.isfile(candidate):
            return candidate
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return None


def parse_names_from_yaml(yaml_path):
    """Extract the names list from a data.yaml file.

    Supports both list format:   names: ['a', 'b']
    and block sequence format:   names:\n  - a\n  - b
    Falls back to pyyaml if available.
    """
    try:
        import yaml
        with open(yaml_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        names = data.get('names', [])
        if isinstance(names, list):
            return [str(n) for n in names]
        if isinstance(names, dict):
            return [str(names[k]) for k in sorted(names.keys())]
        return []
    except ImportError:
        pass

    # Simple fallback parser (no pyyaml)
    with open(yaml_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Inline list: names: ['cat', 'dog']  or  names: [cat, dog]
    m = re.search(r'^names\s*:\s*\[([^\]]+)\]', content, re.MULTILINE)
    if m:
        return [s.strip().strip("'\"") for s in m.group(1).split(',') if s.strip()]

    # Block sequence:
    # names:
    #   - cat
    #   - dog
    m = re.search(r'^names\s*:\s*\n((?:[ \t]*-[ \t]+.+\n?)+)', content, re.MULTILINE)
    if m:
        return [re.sub(r'^[ \t]*-[ \t]+', '', line).strip().strip("'\"")
                for line in m.group(1).splitlines() if line.strip()]

    # Block dict:
    # names:
    #   0: cat
    #   1: dog
    m = re.search(r'^names\s*:\s*\n((?:[ \t]*\d+\s*:.+\n?)+)', content, re.MULTILINE)
    if m:
        pairs = []
        for line in m.group(1).splitlines():
            line = line.strip()
            if not line:
                continue
            colon = line.index(':')
            idx = int(line[:colon].strip())
            name = line[colon + 1:].strip().strip("'\"")
            pairs.append((idx, name))
        return [name for _, name in sorted(pairs)]

    return []

TXT_EXT = '.txt'
ENCODE_METHOD = DEFAULT_ENCODING

class YOLOWriter:

    def __init__(self, folder_name, filename, img_size, database_src='Unknown', local_img_path=None):
        self.folder_name = folder_name
        self.filename = filename
        self.database_src = database_src
        self.img_size = img_size
        self.box_list = []
        self.local_img_path = local_img_path
        self.verified = False

    def add_bnd_box(self, x_min, y_min, x_max, y_max, name, difficult):
        bnd_box = {'xmin': x_min, 'ymin': y_min, 'xmax': x_max, 'ymax': y_max}
        bnd_box['name'] = name
        bnd_box['difficult'] = difficult
        self.box_list.append(bnd_box)

    def bnd_box_to_yolo_line(self, box, class_list=[]):
        x_min = box['xmin']
        x_max = box['xmax']
        y_min = box['ymin']
        y_max = box['ymax']

        x_center = float((x_min + x_max)) / 2 / self.img_size[1]
        y_center = float((y_min + y_max)) / 2 / self.img_size[0]

        w = float((x_max - x_min)) / self.img_size[1]
        h = float((y_max - y_min)) / self.img_size[0]

        # PR387
        box_name = box['name']
        if box_name not in class_list:
            class_list.append(box_name)

        class_index = class_list.index(box_name)

        return class_index, x_center, y_center, w, h

    def save(self, class_list=[], target_file=None):

        out_file = None  # Update yolo .txt
        out_class_file = None   # Update class list .txt

        if target_file is None:
            out_file = open(
            self.filename + TXT_EXT, 'w', encoding=ENCODE_METHOD)
            classes_file = os.path.join(os.path.dirname(os.path.abspath(self.filename)), "classes.txt")
            out_class_file = open(classes_file, 'w')

        else:
            out_file = codecs.open(target_file, 'w', encoding=ENCODE_METHOD)
            classes_file = os.path.join(os.path.dirname(os.path.abspath(target_file)), "classes.txt")
            out_class_file = open(classes_file, 'w')


        for box in self.box_list:
            class_index, x_center, y_center, w, h = self.bnd_box_to_yolo_line(box, class_list)
            # print (classIndex, x_center, y_center, w, h)
            out_file.write("%d %.6f %.6f %.6f %.6f\n" % (class_index, x_center, y_center, w, h))

        # print (classList)
        # print (out_class_file)
        for c in class_list:
            out_class_file.write(c+'\n')

        out_class_file.close()
        out_file.close()



class YoloReader:

    def __init__(self, file_path, image, class_list_path=None):
        # shapes type:
        # [labbel, [(x1,y1), (x2,y2), (x3,y3), (x4,y4)], color, color, difficult]
        self.shapes = []
        self.file_path = file_path

        dir_path = os.path.dirname(os.path.realpath(self.file_path))

        yaml_path = find_data_yaml(dir_path)
        if yaml_path is not None:
            self.class_list_path = yaml_path
            self.classes = parse_names_from_yaml(yaml_path)
            print('YoloReader: loaded classes from {}'.format(yaml_path))
        else:
            raise FileNotFoundError(
                'data.yaml not found in {} or any parent directory'.format(dir_path)
            )

        # print (self.classes)

        img_size = [image.height(), image.width(),
                    1 if image.isGrayscale() else 3]

        self.img_size = img_size

        self.verified = False
        # try:
        self.parse_yolo_format()
        # except:
        #     pass

    def get_shapes(self):
        return self.shapes

    def add_shape(self, label, x_min, y_min, x_max, y_max, difficult):

        points = [(x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max)]
        self.shapes.append((label, points, None, None, difficult))

    def yolo_line_to_shape(self, class_index, x_center, y_center, w, h):
        idx = int(class_index)
        if idx >= len(self.classes):
            label = str(idx)
        else:
            label = self.classes[idx]

        x_min = max(float(x_center) - float(w) / 2, 0)
        x_max = min(float(x_center) + float(w) / 2, 1)
        y_min = max(float(y_center) - float(h) / 2, 0)
        y_max = min(float(y_center) + float(h) / 2, 1)

        x_min = round(self.img_size[1] * x_min)
        x_max = round(self.img_size[1] * x_max)
        y_min = round(self.img_size[0] * y_min)
        y_max = round(self.img_size[0] * y_max)

        return label, x_min, y_min, x_max, y_max

    def parse_yolo_format(self):
        bnd_box_file = open(self.file_path, 'r')
        for bndBox in bnd_box_file:
            class_index, x_center, y_center, w, h = bndBox.strip().split(' ')
            label, x_min, y_min, x_max, y_max = self.yolo_line_to_shape(class_index, x_center, y_center, w, h)

            # Caveat: difficult flag is discarded when saved as yolo format.
            self.add_shape(label, x_min, y_min, x_max, y_max, False)
