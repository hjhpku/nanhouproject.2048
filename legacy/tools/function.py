# coding=utf-8
# 定义了一个散点函数类


class Function:
    """
    一个散点函数类，用于储存函数计算结果、绘制函数、便捷进行计算
    """

    def __init__(self, name='', x_name='', y_name=''):
        """

        :param name: 函数名
        :param x_name: 自变量名
        :param y_name: 因变量名
        """
        self.name = name
        self.x_name = x_name
        self.y_name = y_name
        self.val = []  # 以一个二元元组存储一个坐标，构成散点列表

    def calculate(self, f):
        """

        :param f: 一个二元函数，返回其作用于一个以二元元组形式储存的坐标后得到的二元元组新坐标
        :return: None
        """
        for i in range(len(self.val)):
            self.val[i] = f(self.val[i])

    def changeName(self, name, x_name, y_name):
        self.name = name
        self.x_name = x_name
        self.y_name = y_name

    def getx(self, item):
        a = 0
        b = len(self.val) - 1
        if item < self.val[a][0]:
            return self.val[a]
        if item > self.val[b][0]:
            return self.val[b]
        while a < b:
            if self.val[a][0] == item:
                return self.val[a]
            if self.val[b][0] == item:
                return self.val[b]
            if b - a <= 1:
                return self.val[a]
            c = (b - a) // 2
            if item < self.val[c][0]:
                b = c
            else:
                a = c

    def vibration(self):
        amplitude = Function(name='vibration of {}'.format(self.name), x_name='times', y_name='amplitude')
        period = Function(name='vibration of {}'.format(self.name), x_name='times', y_name='period')
        if len(self.val) < 2:
            return amplitude, period
        state = 0
        beginPos = self.val[0][0]
        beginVal = middleVal = self.val[0][1]
        times = 0
        for i in range(1, len(self.val) - 1):
            if (self.val[i][1] > self.val[i - 1][1]) ^ (self.val[i + 1][1] > self.val[i][1]):
                if state:
                    period.append((times, self.val[i][0] - beginPos))
                    amplitude.append((times, (abs(beginVal - middleVal) + abs(middleVal - self.val[i][1])) / 2))
                    beginPos = self.val[i][0]
                    beginVal = self.val[i][1]
                    state = 0
                    times += 1
                else:
                    middleVal = self.val[i][1]
                    state = 1
        i = len(self.val) - 1
        if state:
            period.append((times, self.val[i][0] - beginPos))
            amplitude.append((times, (abs(beginVal - middleVal) + abs(middleVal - self.val[i][1])) / 2))
        return period, amplitude

    def __getitem__(self, item):
        return self.val[item]

    def __len__(self):
        return len(self.val)

    def __str__(self):
        return str(self.val)
    __repr__ = __str__

    def append(self, item):
        self.val.append(item)

    def __sub__(self, other):
        if len(self.val) != len(other):
            return None
        ret = Function('{} - {}'.format(self.name, other.name), x_name=self.x_name, y_name=self.y_name)
        for i in range(len(self.val)):
            ret.append((self.val[i][0], self.val[i][1] - other.val[i][1]))
        return ret

    def sort(self):
        self.val.sort(key=lambda x: x[0])

    def average_per_section(self, beg, end, width, offset):
        self.sort()
        new = Function(self.name, self.x_name, self.y_name)

        id_beg = 0
        _beg = beg
        while _beg < end:
            sum = num = 0
            for id in range(id_beg, len(self.val)):
                if self.val[id][0] > _beg:
                    id_beg = id
                    for _id in range(id_beg, len(self.val)):
                        if self.val[_id][0] > _beg + width:
                            if num > 0:
                                new.append((_beg + width / 2, sum / num))
                            break
                        sum += self.val[_id][1]
                        num += 1
                    break
            _beg += offset
        return new
